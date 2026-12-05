"""Refit Model A after excluding two sets of uncertain facility links.

Run steps 01, 02, check_linkage.py and 12 from the repository root first.
The two exclusions were specified after the main analysis and are tested
separately against its original sample.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

import irf_common as legacy
from _infra.model_publication import current_result_dir, model_inputs, publish_batch
from mode_mix_post_audit import construct, checked_fit, EXPOSURES, ADJUST, OUTCOMES

OUT = Path('data/processed/linkage_sensitivity')
PRIMARY = Path('data/processed/mode_mix_post_audit')
LINKAGE = Path('data/processed/linkage_audit/linkage_check.csv')
MODEL_A = 'A_complete_composition'
L1_FINGERPRINT = 'c4f6f60ce0cd92aa45df8c16b2a8ce113b89e022c144bd8a08dbaa242ae162b2'
VARIANTS = ['A_original', 'L1_exclude_fixed_28', 'L2_exclude_260141']


def identifier_digest(identifiers):
    return hashlib.sha256(('\n'.join(sorted(identifiers)) + '\n').encode()).hexdigest()


def select_sample(frame, excluded):
    if not frame.ccn.is_unique:
        raise ValueError('Duplicate CCN')
    excluded = set(excluded)
    if not excluded <= set(frame.ccn):
        raise ValueError('Registered exclusion absent from baseline sample')
    return frame.loc[~frame.ccn.isin(excluded)].copy()


def registered_exclusions(linkage, sample_ids):
    if not linkage.ccn.is_unique or not linkage.ccn_source.is_unique:
        raise ValueError('Duplicate linkage key')
    low = linkage.low_confidence.astype('string').str.strip().str.lower()
    if not low.isin(['true', 'false']).all():
        raise ValueError('Invalid low-confidence flag')
    flags = low.eq('true') | linkage.link.eq('crosswalk: ambiguous_resolved')
    ids = set(linkage.loc[linkage.ccn.isin(sample_ids) & flags, 'ccn'])
    if identifier_digest(ids) != L1_FINGERPRINT:
        raise ValueError('Registered L1 identifiers changed; review and register a new version')
    single = linkage.loc[linkage.ccn_source.eq('26T141'), 'ccn']
    if list(single) != ['260141'] or '260141' not in sample_ids:
        raise ValueError('Registered L2 link changed')
    return {'A_original': set(), 'L1_exclude_fixed_28': ids,
            'L2_exclude_260141': {'260141'}}


def cross_check(sample, outcome, terms):
    (tab, _, clusters), X, names = checked_fit(sample, outcome, terms)
    reference = sm.OLS(sample[outcome].to_numpy(float), X).fit(
        cov_type='cluster', cov_kwds={'groups': sample.state.to_numpy(), 'use_correction': True}, use_t=True)
    ce = float(np.max(np.abs(tab.loc[names, 'coef'].to_numpy() - reference.params)))
    se = float(np.max(np.abs(tab.loc[names, 'se'].to_numpy() - reference.bse)))
    if max(ce, se) >= 1e-6:
        raise RuntimeError('statsmodels comparison failed')
    diag = {'n': len(sample), 'clusters': clusters, 'rank': int(np.linalg.matrix_rank(X)),
            'design_columns': X.shape[1], 'reference_state': sorted(sample.state.unique())[0],
            'singleton_clusters': int(sample.state.value_counts().eq(1).sum()),
            'physician_owned_n': int(sample.physician.eq(1).sum()),
            'physician_owned_states': int(sample.loc[sample.physician.eq(1), 'state'].nunique()),
            'status': 'success', 'coefficient_error': ce, 'se_error': se}
    return tab, diag


def build_results(dest, primary):
    if Path.cwd().resolve() != Path(__file__).resolve().parents[1]:
        raise SystemExit('Run from the project root')
    data, _ = construct()
    terms = EXPOSURES + ADJUST + legacy.imp_terms(data)
    old = pd.read_csv(primary / 'primary_12.csv')
    members = pd.read_csv(primary / 'model_membership_private.csv', dtype=str)
    links = pd.read_csv(LINKAGE, dtype={'ccn': str, 'ccn_source': str})
    baseline = {}
    checks = []
    # Reproduce all baseline outcomes before fitting any sensitivity.
    for outcome, y in OUTCOMES.items():
        s = data.dropna(subset=[y, 'state'] + terms).copy()
        ids = set(members.loc[members.model.eq(MODEL_A) & members.outcome.eq(outcome), 'ccn'])
        if set(s.ccn) != ids or not s.ccn.is_unique:
            raise ValueError('Baseline membership mismatch')
        prior = old.loc[old.outcome.eq(outcome)].set_index('term')
        if len(prior) != 4 or not prior.index.is_unique or set(prior.index) != set(EXPOSURES):
            raise ValueError('Invalid saved baseline results')
        tab, diag = cross_check(s, y, terms)
        err = max(float(np.max(np.abs(tab.loc[EXPOSURES, c].to_numpy() -
                                      prior.loc[EXPOSURES, c].to_numpy())))
                  for c in ['coef', 'se', 'ci_low', 'ci_high', 'p'])
        if err >= 1e-10 or not prior.n.eq(len(s)).all():
            raise RuntimeError('Baseline results not reproduced; stop before sensitivity fits')
        checks.append({'outcome': outcome, 'max_error': err})
        baseline[outcome] = (s, tab, diag, registered_exclusions(links, ids))
    estimates, diagnostics, membership, full, errors = [], [], [], [], []
    for variant in VARIANTS:
        for outcome, y in OUTCOMES.items():
            base, base_tab, base_diag, exclusions = baseline[outcome]
            s = select_sample(base, exclusions[variant])
            diag = {'variant': variant, 'outcome': outcome, 'n': len(s),
                    'excluded_n': len(exclusions[variant])}
            membership.append(s[['ccn']].assign(variant=variant, outcome=outcome))
            try:
                tab, fit_diag = (base_tab, base_diag) if variant == 'A_original' else cross_check(s, y, terms)
                diag.update(fit_diag)
                full.append(tab.reset_index().assign(variant=variant, outcome=outcome, n=len(s),
                                                      clusters=fit_diag['clusters']))
                for term in EXPOSURES:
                    r, r0 = tab.loc[term], base_tab.loc[term]
                    estimates.append({'variant': variant, 'outcome': outcome, 'term': term,
                        'status': 'success', 'n': len(s), 'clusters': fit_diag['clusters'],
                        **{c: float(r[c]) for c in ['coef', 'se', 'ci_low', 'ci_high', 'p']},
                        'delta_from_A': float(r.coef - r0.coef),
                        'same_direction_as_A': bool(np.sign(r.coef) == np.sign(r0.coef)),
                        'ci_includes_zero': bool(r.ci_low <= 0 <= r.ci_high),
                        'q_bh_A_only': float(old.loc[old.outcome.eq(outcome) &
                            old.term.eq(term), 'q_bh_primary_12'].iloc[0]) if variant == 'A_original' else np.nan,
                        'multiplicity': 'BH across original A 12 only' if variant == 'A_original'
                                        else 'unadjusted sensitivity'})
            except (ValueError, RuntimeError, np.linalg.LinAlgError) as e:
                diag.update(status='failed', error=str(e))
                errors.append(dict(diag))
                estimates.extend({'variant': variant, 'outcome': outcome, 'term': t,
                                  'status': 'failed', 'n': len(s), 'error': str(e)} for t in EXPOSURES)
            diagnostics.append(diag)
    result = pd.DataFrame(estimates)
    if len(result) != 36:
        raise RuntimeError('Incomplete disclosure')
    verification = {'post_results': True, 'registered_before_fit': True, 'baseline_checks': checks,
        'successful_model_count': sum(d['status'] == 'success' for d in diagnostics),
        'successful_new_model_count': sum(d['status'] == 'success' and d['variant'] != 'A_original'
                                          for d in diagnostics), 'errors': errors,
        'L1_identifier_sha256': L1_FINGERPRINT}
    lines = ['# Registered linkage sensitivity results', '',
        'Post-results exploratory analysis. L1/L2 p-values and CIs are unadjusted for multiple comparisons.',
        'A q-values apply to original A 12 terms only. These checks do not validate every linkage.', '',
        '| Outcome | Exposure | A | L1 | L2 |', '|---|---|---|---|---|']
    for o in OUTCOMES:
        for t in EXPOSURES:
            cells = []
            for v in VARIANTS:
                r = result.loc[result.variant.eq(v) & result.outcome.eq(o) & result.term.eq(t)].iloc[0]
                cells.append(f'{r.coef:.4f} [{r.ci_low:.4f}, {r.ci_high:.4f}]; p={r.p:.6g}'
                             if r.status == 'success' else 'FAILED: ' + r.error)
            lines.append('| ' + ' | '.join([o, t] + cells) + ' |')
    lines.extend(['', 'DTC/RSRR units: outcome percentage points; PAY: $1,000 per stay.',
        'group10: +10 exposure percentage points; other exposures: +5 points.',
        'Intervals crossing zero in one version only do not establish a significant difference between versions.',
        'See model_checks.csv for sample sizes, clusters, matrix rank, sparse groups and fit status.'])
    console = json.dumps(verification, indent=2) + '\n\n' + pd.DataFrame(diagnostics).to_string(index=False)
    console += '\n\n' + result.to_string(index=False) + '\n'
    result.to_csv(dest / 'all_36_comparison.csv', index=False)
    pd.DataFrame(diagnostics).to_csv(dest / 'model_checks.csv', index=False)
    pd.concat(membership, ignore_index=True).to_csv(dest / 'membership_private.csv', index=False)
    if full:
        pd.concat(full, ignore_index=True).to_csv(dest / 'all_model_terms.csv', index=False)
    (dest / 'comparison.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (dest / 'full_console_output.txt').write_text(console, encoding='utf-8')
    (dest / 'verification.json').write_text(json.dumps(verification, indent=2) + '\n', encoding='utf-8')
    print(console, flush=True)
    if errors:
        raise RuntimeError('Sensitivity fits failed; unpublished diagnostics retained')


REQUIRED_FILES = ['all_36_comparison.csv', 'model_checks.csv', 'membership_private.csv', 'all_model_terms.csv', 'comparison.md', 'full_console_output.txt', 'verification.json']


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--show-current', action='store_true', help='Print the latest successful result directory')
    if parser.parse_args().show_current:
        print(current_result_dir(OUT))
        return
    inputs = model_inputs('src/13_linkage_sensitivity.py') + [
        LINKAGE, PRIMARY / 'primary_12.csv', PRIMARY / 'model_membership_private.csv',
    ]
    with publish_batch(OUT, REQUIRED_FILES, inputs) as dest:
        build_results(dest, PRIMARY)
    print('Linkage sensitivity results:', current_result_dir(OUT))


if __name__ == '__main__':
    main()
