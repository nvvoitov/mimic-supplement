"""Article analysis, exported from the original code cells for command-line use."""
import os
for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "VECLIB_MAXIMUM_THREADS",
            "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[var] = "1"

# Core scientific stack
import numpy as np
import pandas as pd

# Plotting
import plotly.express as px
import plotly.io as pio

from pathlib import Path
import argparse
import sources

# SEM
from semopy import Model, calc_stats

# Robustness loop
import warnings
from tqdm import tqdm

parser = argparse.ArgumentParser(description=__doc__)
sources.args(parser)
parser.add_argument("--seed", type=int, default=20260927)
parser.add_argument("--draws", type=int, default=500)
parser.add_argument("--show", action="store_true", help="Open the interactive plots")
parser.add_argument("--figures", type=Path, help="Write self-contained Plotly HTML figures")
options = parser.parse_args()
if options.draws < 2:
    parser.error("At least two draws are required.")
np.random.seed(options.seed)
inputs = sources.prepare(options.inputs, options.offline, article=True)


def display(table):
    print(table.to_string())


def draw(fig, name):
    if options.figures:
        options.figures.mkdir(exist_ok=True, parents=True)
        fig.write_html(options.figures / (name + ".html"), auto_open=False)
    if options.show:
        fig.show()


# Clean black-and-white template based on simple_white
pub_template = pio.templates['simple_white']
pub_template.layout.update(
    font=dict(family='Serif', size=14, color='black'),
    title_font=dict(size=16, family='Serif'),
    legend=dict(font=dict(size=12), bgcolor='rgba(255,255,255,0.8)',
                bordercolor='black', borderwidth=0.5),
    xaxis=dict(showgrid=False, linecolor='black', linewidth=1, mirror=True,
               title_font=dict(size=14), tickfont=dict(size=12)),
    yaxis=dict(showgrid=False, linecolor='black', linewidth=1, mirror=True,
               title_font=dict(size=14), tickfont=dict(size=12)),
    plot_bgcolor='white', paper_bgcolor='white',
    margin=dict(l=60, r=20, t=40, b=50),
)
pio.templates.default = pub_template

# Black-and-white palette (distinguishable via lightness steps)
PUB_COLORS = [
    '#000000', '#555555', '#888888', '#AAAAAA', '#CCCCCC',
    '#333333', '#666666', '#999999', '#BBBBBB', '#DDDDDD',
]


variables_sem = {

    # ── INDICATORS (η → Y) ──────────────────────────────────────────
    # All population-based rates; η inherits "% of population" units
    # via λ=1 anchor on IT.NET.USER.ZS.
    'IT.NET.USER.ZS':    'Individuals using the Internet (% of population)',          # λ=1 anchor
    'IT.CEL.SETS.P2':    'Mobile cellular subscriptions (per 100 people)',             # primary device access, esp. developing countries
    'SL.SRV.EMPL.ZS':    'Employment in services (% of total employment)',             # sectoral shift manifestation
    'IT.NET.SECR.P6':    'Secure Internet servers (per 1 million people)',             # digital infrastructure density
    'TM.VAL.ICTG.ZS.UN': 'ICT goods imports (% of total goods imports)',               # device demand reflecting adoption
    'BX.GSR.CCIS.ZS':    'ICT service exports (% of service exports, BoP)',            # platform ecosystem output
    'IC.BUS.NDNS.ZS':    'New business density (new registrations per 1,000 ages 15-64)',  # entrepreneurial creative destruction

    # ── CAUSES (X → η) ──────────────────────────────────────────────
    # Schumpeterian prerequisites: innovation, human capital, institutions,
    # finance, infrastructure, agglomeration.

    # Innovation / technology frontier
    'GB.XPD.RSDV.GD.ZS': 'Research and development expenditure (% of GDP)',
    # Human capital / absorptive capacity
    'SE.TER.CUAT.BA.ZS': 'Educational attainment, at least Bachelor (% of population 25+)',
    # Institutional quality (one indicator to avoid WGI multicollinearity)
    'RQ.PER.RNK':        'Regulatory Quality: Percentile Rank',
    # Financial infrastructure
    'FB.ATM.TOTL.P5':    'Automated teller machines (ATMs) (per 100,000 adults)',
    'FS.AST.PRVT.GD.ZS': 'Domestic credit to private sector (% of GDP)',
    # Digital infrastructure
    'IT.NET.BBND.P2':    'Fixed broadband subscriptions (per 100 people)',
    # Basic infrastructure
    'EG.ELC.ACCS.ZS':    'Access to electricity (% of population)',
    # Agglomeration / demand density
    'SP.URB.TOTL.IN.ZS': 'Urban population (% of total population)',
    # Openness to global platforms
    'NE.TRD.GNFS.ZS':    'Trade (% of GDP)',
}

short_names = {
    # Indicators
    'IT.NET.USER.ZS':    'internet',
    'IT.CEL.SETS.P2':    'mobile',
    'SL.SRV.EMPL.ZS':    'serv_empl',
    'IT.NET.SECR.P6':    'servers',
    'TM.VAL.ICTG.ZS.UN': 'ict_import',
    'BX.GSR.CCIS.ZS':    'ict_export',
    'IC.BUS.NDNS.ZS':    'new_biz',
    # Causes
    'GB.XPD.RSDV.GD.ZS': 'rnd',
    'SE.TER.CUAT.BA.ZS': 'bachelor',
    'RQ.PER.RNK':        'reg_qual',
    'FB.ATM.TOTL.P5':    'atm_density',
    'FS.AST.PRVT.GD.ZS': 'credit',
    'IT.NET.BBND.P2':    'broadband',
    'EG.ELC.ACCS.ZS':    'electricity',
    'SP.URB.TOTL.IN.ZS': 'urban',
    'NE.TRD.GNFS.ZS':    'trade',
}

indicators = ['internet', 'mobile', 'serv_empl', 'servers',
              'ict_import', 'ict_export', 'new_biz']

causes = ['rnd', 'bachelor', 'reg_qual', 'atm_density',
          'credit', 'broadband', 'electricity', 'urban', 'trade']


countries = inputs.metadata()
original_data = pd.read_csv(inputs.panel)
print(f"Loaded {inputs.panel}")

# Apply short variable names and restrict to the analysis window
df_eda = original_data.rename(columns=short_names)
df_eda = df_eda[df_eda['year'] < 2023]
df_eda = df_eda[['country', 'year'] + indicators + causes]

print(f'Data shape: {df_eda.shape}')
print(
    f"countries in data: {df_eda['country'].nunique()} | "
    f"countries in metadata: {len(countries)} | "
    f"indicators: {len(indicators)} | causes: {len(causes)}"
)


# Log-transform right-skewed variables (counts and shares spanning orders of magnitude)
log_vars = ['trade', 'mobile', 'credit', 'atm_density', 'servers']
for v in log_vars:
    if v in df_eda.columns:
        df_eda[v] = np.log1p(df_eda[v])

# Drop columns missing in more than 80% of rows
id_cols = ['country', 'year']
num_cols = [c for c in df_eda.columns if c not in id_cols]
to_drop = [c for c in num_cols if df_eda[c].isna().mean() > 0.80]
num_cols = [c for c in num_cols if c not in to_drop]
df_eda = df_eda[id_cols + num_cols].copy().sort_values(['country', 'year'])

if to_drop:
    print(f'Dropped (>80% NA): {to_drop}')


# Drop countries below the completeness threshold, then listwise-delete remaining gaps
model_vars = indicators + causes

# Per-country completeness: mean non-null share across model_vars × years
completeness = (
    df_eda.groupby('country')[model_vars]
    .apply(lambda g: g.notna().mean().mean())
)

MIN_COMPLETENESS = 0.30  # empirically the lowest threshold at which SEM still fits cleanly
keep = completeness[completeness >= MIN_COMPLETENESS].index
drop = completeness[completeness < MIN_COMPLETENESS].index
print(f'Dropping {len(drop)} countries (<{MIN_COMPLETENESS:.0%} complete); keeping {len(keep)}.')

df_eda = (
    df_eda[df_eda['country'].isin(keep)][['country', 'year'] + model_vars]
    .dropna()
    .reset_index(drop=True)
)

print(f"Final: {df_eda['country'].nunique()} countries, {len(df_eda)} observations")
print(f"Years: {df_eda['year'].min()}–{df_eda['year'].max()}")


# Summary statistics as a markdown table
print('| Variable | Min | Mean | Max |')
print('|----------|-----|------|-----|')
for col in num_cols:
    print(f'| {col} | {df_eda[col].min():.2f} | {df_eda[col].mean():.2f} | {df_eda[col].max():.2f} |')


# Correlation matrix (lower triangle)
corr_matrix = df_eda.drop(columns=['year', 'country']).corr()
mask = np.triu(np.ones_like(corr_matrix, dtype=bool), k=1)
corr_matrix_masked = corr_matrix.mask(mask)

fig = px.imshow(
    corr_matrix_masked, text_auto='.2f',
    color_continuous_scale='RdBu_r', aspect='auto',
)
fig.update_layout(height=900, coloraxis_colorbar=dict(title='r'))
draw(fig, 'correlation_matrix')


sem_base = df_eda.copy()

# ── Mundlak decomposition ────────────────────────────────────────────
for var in causes:
    sem_base[f'{var}_mean']   = sem_base.groupby('country')[var].transform('mean')
    sem_base[f'{var}_within'] = sem_base[var] - sem_base[f'{var}_mean']

within_causes  = [f'{v}_within' for v in causes]
between_causes = [f'{v}_mean'   for v in causes]

# ── Model specification ──────────────────────────────────────────────
indicator_block = ' + '.join(indicators[1:])   # first indicator anchored at 1
within_block    = ' + '.join(within_causes)
between_block   = ' + '.join(between_causes)

model_spec = f"""
# Measurement model (λ=1 on internet for scale identification)
platform =~ 1*internet + {indicator_block}

# Within-country associations
platform ~ {within_block}

# Between-country associations
platform ~ {between_block}
"""
print(model_spec)

# ── Estimation (DWLS = diagonally weighted least squares) ────────────
fit_vars = indicators + within_causes + between_causes
m = Model(model_spec)
m.fit(sem_base[fit_vars], obj='DWLS')

# ── Fit indices ──────────────────────────────────────────────────────
stats = calc_stats(m)
print('\nFit indices:')
for k in ['CFI', 'TLI', 'RMSEA', 'AIC', 'BIC']:
    if k in stats:
        v = stats[k]
        print(f'  {k}: {v:.4f}' if isinstance(v, float) else f'  {k}: {v}')

# ── Structural results ───────────────────────────────────────────────
results = m.inspect()
structural = results[(results['lval'] == 'platform') & (results['op'] == '~')].copy()

within_eff  = structural[structural['rval'].str.endswith('_within')].copy()
between_eff = structural[structural['rval'].str.endswith('_mean')].copy()
within_eff['var']  = within_eff['rval'].str.replace('_within', '', regex=False)
between_eff['var'] = between_eff['rval'].str.replace('_mean', '', regex=False)

cols = ['var', 'Estimate', 'Std. Err', 'p-value']
print('\n── WITHIN ──')
print(within_eff[cols].to_string(index=False))
print('\n── BETWEEN ──')
print(between_eff[cols].to_string(index=False))

# ── Descriptive comparison, not a test of coefficient equality ────────────
comp = pd.merge(
    within_eff[['var', 'Estimate', 'p-value']],
    between_eff[['var', 'Estimate', 'p-value']],
    on='var', suffixes=('_w', '_b'),
)
comp['diff'] = comp['Estimate_b'] - comp['Estimate_w']
comp['sig_diverges'] = (comp['p-value_w'] < 0.05) != (comp['p-value_b'] < 0.05)
print('\n── COMPARISON OF POINT ESTIMATES ──')
print(comp.to_string(index=False))
print(f"\nDiverging significance: {comp['sig_diverges'].sum()} / {len(comp)}")

# ── Latent scores ────────────────────────────────────────────────────
sem_base['eta'] = m.predict_factors(sem_base[fit_vars])['platform']
print('\n── η by country (top 20 by mean) ──')
print(
    sem_base.groupby('country')['eta'].agg(['mean', 'std', 'min', 'max'])
    .sort_values('mean', ascending=False).head(20)
)

# ── Measurement loadings ─────────────────────────────────────────────
loadings = results[(results['rval'] == 'platform') & (results['op'] == '~')].copy()
print('\n── LOADINGS ──')
print(loadings[['lval', 'rval', 'Estimate', 'Std. Err', 'p-value']].to_string(index=False))

# ── Variance decomposition ───────────────────────────────────────────
decomp = pd.DataFrame([{
    'var': v,
    'between_pct': 100 * sem_base[f'{v}_mean'].var()   / sem_base[v].var(),
    'within_pct':  100 * sem_base[f'{v}_within'].var() / sem_base[v].var(),
} for v in causes])
print('\n── VARIANCE DECOMPOSITION ──')
print(decomp.to_string(index=False))


# ── Figures for the MIMIC SEM section (plotly, publication quality) ──

# 1. Within vs between coefficients
comp_long = pd.concat([
    comp[['var', 'Estimate_w']].rename(columns={'Estimate_w': 'Estimate'}).assign(Effect='Within'),
    comp[['var', 'Estimate_b']].rename(columns={'Estimate_b': 'Estimate'}).assign(Effect='Between'),
])
fig1 = px.bar(
    comp_long, x='var', y='Estimate', color='Effect', barmode='group',
    labels={'var': 'Variable', 'Estimate': 'Coefficient'},
    color_discrete_sequence=[PUB_COLORS[0], PUB_COLORS[1]],
)
fig1.add_hline(y=0, line_dash='dash', line_color='black', line_width=0.5)
fig1.update_layout(height=450, xaxis_tickangle=-45)
draw(fig1, 'within_vs_between_effects')

# 2. Significance comparison scatter
fig2 = px.scatter(
    comp, x='p-value_w', y='p-value_b', text='var',
    labels={'p-value_w': 'p-value (within)', 'p-value_b': 'p-value (between)'},
    color_discrete_sequence=[PUB_COLORS[2]],
)
fig2.update_traces(textposition='top center', marker=dict(size=10))
fig2.add_hline(y=0.05, line_dash='dash', line_color='red', line_width=0.8)
fig2.add_vline(x=0.05, line_dash='dash', line_color='red', line_width=0.8)
fig2.update_layout(height=450)
draw(fig2, 'significance_comparison')

# 3. Top-10 country trajectories of η
top10 = sem_base.groupby('country')['eta'].mean().nlargest(10).index
fig3 = px.line(
    sem_base[sem_base['country'].isin(top10)].sort_values('year'),
    x='year', y='eta', color='country', markers=True,
    labels={'eta': 'η (latent)', 'year': 'Year', 'country': 'Country'},
    color_discrete_sequence=PUB_COLORS,
)
fig3.update_layout(height=450)
draw(fig3, 'top10_country_trajectories')

# 4. Variance decomposition (stacked)
decomp_long = decomp.melt(id_vars='var', var_name='Component', value_name='%')
decomp_long['Component'] = decomp_long['Component'].map(
    {'between_pct': 'Between', 'within_pct': 'Within'}
)
fig4 = px.bar(
    decomp_long, x='var', y='%', color='Component',
    labels={'var': 'Variable', '%': '% of total variance'},
    color_discrete_sequence=[PUB_COLORS[0], PUB_COLORS[1]],
)
fig4.update_layout(height=450, xaxis_tickangle=-45, barmode='stack')
draw(fig4, 'variance_decomposition')


# Shift η so its minimum is 0
eta_shifted = sem_base['eta'] - sem_base['eta'].min()

# Scale so country-year maximum ≤ internet penetration for that observation
sem_base['eta_pct'] = (eta_shifted / eta_shifted.max()) * sem_base['internet']

# Attach country metadata (ISO code, income level, region)
sem_base = sem_base.merge(countries, left_on='country', right_on='name', how='left')


# Percentile tables of eta_pct by income group, first and last year of the panel
min_year = sem_base['year'].min()
max_year = sem_base['year'].max()


def make_percentile_table(df, year, group_col='region', value_col='eta_pct'):
    df_year = df[df['year'] == year]
    percentiles = (
        df_year.groupby(group_col)[value_col]
        .quantile([0.1, 0.5, 0.9])
        .unstack()
    )
    percentiles.columns = ['p10', 'p50', 'p90']
    return percentiles.T


table_min = make_percentile_table(sem_base, min_year, group_col='incomeLevel')
table_max = make_percentile_table(sem_base, max_year, group_col='incomeLevel')

print(f'Percentiles by income group, {min_year}:')
display(table_min)

print(f'Percentiles by income group, {max_year}:')
display(table_max)


# ── Parsimonious specification for robustness checks ─────────────────
spec = f"""
platform =~ 1*internet + {' + '.join(indicators[1:])}
platform ~ {' + '.join(causes)}
"""


def fit_and_extract(data, spec, causes, indicators):
    """Fit MIMIC model and return {coefficient: estimate}; None if fit fails."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            m = Model(spec)
            if not m.fit(data[indicators + causes], obj='DWLS').success:
                return None
            res = m.inspect(information=None)

            coefs = {}
            # Structural coefficients: platform ~ cause
            for _, row in res[(res['lval'] == 'platform') & (res['op'] == '~')].iterrows():
                coefs[f'γ_{row["rval"]}'] = row['Estimate']
            # Loadings: indicator ~ platform (semopy convention)
            mask = ((res['rval'] == 'platform') & (res['op'] == '~') &
                    (res['lval'] != 'platform'))
            for _, row in res[mask].iterrows():
                coefs[f'λ_{row["lval"]}'] = row['Estimate']
            # Fit indices
            stats = calc_stats(m)
            for k in ['CFI', 'TLI', 'RMSEA']:
                if k in stats:
                    val = stats[k]
                    coefs[k] = val.values[0] if hasattr(val, 'values') else val
            return coefs
    except Exception:
        return None


# ── 1. Cluster bootstrap (resample countries, not rows) ──────────────
N_BOOT = options.draws
countries_list = sem_base['country'].unique()
boot_results = []

for i in tqdm(range(N_BOOT), desc='Bootstrap'):
    sampled = np.random.choice(countries_list, size=len(countries_list), replace=True)
    frames = []
    for j, c in enumerate(sampled):
        chunk = sem_base[sem_base['country'] == c].copy()
        chunk['country'] = f'{c}_{j}'   # unique id to avoid groupby collision
        frames.append(chunk)
    boot_df = pd.concat(frames, ignore_index=True)

    coefs = fit_and_extract(boot_df, spec, causes, indicators)
    if coefs is not None:
        boot_results.append(coefs)

boot_df_results = pd.DataFrame(boot_results)
print(f'\nConvergence rate: {len(boot_results)/N_BOOT:.1%} ({len(boot_results)}/{N_BOOT})')

boot_summary = boot_df_results.describe(percentiles=[0.025, 0.5, 0.975]).T
boot_summary['CI_95'] = boot_summary.apply(
    lambda r: f"[{r['2.5%']:.3f}, {r['97.5%']:.3f}]", axis=1
)
boot_summary['sig'] = ~((boot_summary['2.5%'] < 0) & (boot_summary['97.5%'] > 0))
print('\n── REDUCED MODEL BOOTSTRAP RESULTS ──')
print(boot_summary[['mean', '50%', '2.5%', '97.5%', 'CI_95', 'sig']].to_string())


# ── 2. Leave-one-country-out (LOCO) ──────────────────────────────────
loco_results = []
for c in tqdm(countries_list, desc='LOCO'):
    loo_df = sem_base[sem_base['country'] != c]
    coefs = fit_and_extract(loo_df, spec, causes, indicators)
    if coefs is not None:
        coefs['dropped'] = c
        loco_results.append(coefs)

loco_df = pd.DataFrame(loco_results)
print(f'\nLOCO convergence: {len(loco_results)}/{len(countries_list)}')

# Baseline coefficients (full sample) for the influence metric
baseline = fit_and_extract(sem_base, spec, causes, indicators)
gamma_cols = [c for c in loco_df.columns if c.startswith('γ_')]

influence = pd.DataFrame({'country': loco_df['dropped']})
for col in gamma_cols:
    boot_se = boot_df_results[col].std() if col in boot_df_results else 1
    influence[col] = abs(loco_df[col].values - baseline[col]) / boot_se
influence['max_influence'] = influence[gamma_cols].max(axis=1)
influence = influence.sort_values('max_influence', ascending=False)

print('\n── MOST INFLUENTIAL COUNTRIES ──')
print(influence.head(15)[['country', 'max_influence'] + gamma_cols[:4]].to_string(index=False))


# ── Figures for the robustness section ───────────────────────────────

# 1. Bootstrap distributions for γ (structural coefficients)
gamma_boot = [c for c in boot_df_results.columns if c.startswith('γ_')]
boot_gamma_long = boot_df_results[gamma_boot].melt(var_name='Coefficient', value_name='Value')
boot_gamma_long['Coefficient'] = boot_gamma_long['Coefficient'].str.replace('γ_', '', regex=False)
fig_b1 = px.box(
    boot_gamma_long, x='Value', y='Coefficient', orientation='h',
    labels={'Value': 'Coefficient', 'Coefficient': ''},
    color_discrete_sequence=[PUB_COLORS[0]],
)
fig_b1.add_vline(x=0, line_dash='dash', line_color='black', line_width=0.8)
fig_b1.update_layout(height=450, showlegend=False)
draw(fig_b1, 'bootstrap_gamma')

# 2. Bootstrap distributions for λ (loadings)
lambda_boot = [c for c in boot_df_results.columns if c.startswith('λ_')]
boot_lambda_long = boot_df_results[lambda_boot].melt(var_name='Loading', value_name='Value')
boot_lambda_long['Loading'] = boot_lambda_long['Loading'].str.replace('λ_', '', regex=False)
fig_b2 = px.box(
    boot_lambda_long, x='Value', y='Loading', orientation='h',
    labels={'Value': 'Loading', 'Loading': ''},
    color_discrete_sequence=[PUB_COLORS[0]],
)
fig_b2.add_vline(x=0, line_dash='dash', line_color='black', line_width=0.8)
fig_b2.update_layout(height=450, showlegend=False)
draw(fig_b2, 'bootstrap_lambda')

# 3. LOCO coefficient stability
loco_long = loco_df[gamma_cols].copy()
loco_long.columns = [c.replace('γ_', '') for c in loco_long.columns]
loco_long['idx'] = range(len(loco_long))
loco_melt = loco_long.melt(id_vars='idx', var_name='Variable', value_name='Coefficient')
fig_b3 = px.scatter(
    loco_melt, x='idx', y='Coefficient', color='Variable', symbol='Variable',
    labels={'idx': 'Country dropped (index)', 'Coefficient': 'Coefficient'},
    opacity=0.5, color_discrete_sequence=PUB_COLORS,
)
for col in gamma_cols:
    fig_b3.add_hline(y=baseline[col], line_dash='dot', line_width=0.5, line_color='grey')
fig_b3.update_layout(height=450)
draw(fig_b3, 'loco_stability')

# 4. Most influential countries
top_infl = influence.head(10)
fig_b4 = px.bar(
    top_infl, x='max_influence', y='country', orientation='h',
    labels={'max_influence': 'Max influence (|Δγ| / SE)', 'country': ''},
    color_discrete_sequence=[PUB_COLORS[2]],
)
fig_b4.update_layout(height=400, yaxis=dict(autorange='reversed'))
draw(fig_b4, 'loco_influential_countries')


# Input series are read by economy ID and year.
hh_cons = inputs.series("NE.CON.PRVT.ZS", article=True).rename(
    columns={"id": "economy", "NE.CON.PRVT.ZS": "hh_cons_pct"})
gdp = inputs.series("NY.GDP.MKTP.CD", article=True).rename(
    columns={"id": "economy", "NY.GDP.MKTP.CD": "gdp_usd"})

# Merge with sem_base via ISO codes
sem_base = sem_base.merge(
    hh_cons, left_on=['id', 'year'], right_on=['economy', 'year'], how='left'
).drop(columns='economy')
sem_base = sem_base.merge(
    gdp, left_on=['id', 'year'], right_on=['economy', 'year'], how='left'
).drop(columns='economy')

print(f"Household consumption coverage: {sem_base['hh_cons_pct'].notna().mean():.1%}")
print(f"GDP coverage: {sem_base['gdp_usd'].notna().mean():.1%}")


# Conditional consumption equivalent, share of GDP (%)
sem_base['platform_gdp_pct'] = (sem_base['eta_pct'] / 100) * sem_base['hh_cons_pct']


# ── Platform economy as % of GDP, faceted by income level ────────────
fig = px.scatter(
    sem_base.dropna(subset=['platform_gdp_pct']),
    x='year', y='platform_gdp_pct', facet_col='incomeLevel',
    labels={'platform_gdp_pct': 'Conditional equivalent (% GDP)',
            'year': 'Year', 'incomeLevel': 'Income group'},
    trendline='lowess', opacity=0.15,
    color_discrete_sequence=[PUB_COLORS[0]],
)
fig.update_layout(height=450)
fig.for_each_annotation(lambda a: a.update(text=a.text.split('=')[-1]))
draw(fig, 'platform_gdp_pct_income')


# ── Platform economy as % of GDP, faceted by region ──────────────────
fig = px.scatter(
    sem_base.dropna(subset=['platform_gdp_pct']),
    x='year', y='platform_gdp_pct', facet_col='region',
    hover_data=['country'],
    labels={'platform_gdp_pct': 'Conditional equivalent (% GDP)',
            'year': 'Year', 'region': 'Region'},
    trendline='lowess', opacity=0.15,
    color_discrete_sequence=[PUB_COLORS[0]],
)
fig.update_layout(height=450)
fig.for_each_annotation(lambda a: a.update(text=a.text.split('=')[-1]))
draw(fig, 'platform_gdp_pct_region')


# ── Percentile tables of platform_gdp_pct by region, first and last year ──
grouping = 'region'
min_year = sem_base['year'].min()
max_year = 2021   # cap at 2021: most economies have hh_cons and GDP through this year


def make_percentile_table(df, year, group_col=grouping, value_col='platform_gdp_pct'):
    df_year = df[df['year'] == year]
    percentiles = (
        df_year.groupby(group_col)[value_col]
        .quantile([0.1, 0.5, 0.9])
        .unstack()
    )
    percentiles.columns = ['p10', 'p50', 'p90']
    return percentiles.T


table_min = make_percentile_table(sem_base, min_year, group_col=grouping)
table_max = make_percentile_table(sem_base, max_year, group_col=grouping)

print(f'Percentiles by {grouping}, {min_year}:')
display(table_min)

print(f'Percentiles by {grouping}, {max_year}:')
display(table_max)


# ── Pivot tables: mean platform_gdp_pct by region and by income, over years ──
result_df_region = pd.pivot_table(
    sem_base, values='platform_gdp_pct',
    index=['region'], columns=['year'], aggfunc='mean',
)
print('Mean platform_gdp_pct by region:')
print(result_df_region.round(2).to_markdown(index=True))

result_df_income = pd.pivot_table(
    sem_base, values='platform_gdp_pct',
    index=['incomeLevel'], columns=['year'], aggfunc='mean',
)
print('\nMean platform_gdp_pct by income group:')
print(result_df_income.round(2).to_markdown(index=True))


fig = px.line(
    sem_base[sem_base['country'] == 'Russian Federation'].dropna(subset=['platform_gdp_pct']),
    x='year', y='platform_gdp_pct',
    labels={'platform_gdp_pct': 'Conditional equivalent (% GDP)', 'year': 'Year'},
    color_discrete_sequence=[PUB_COLORS[0]],
)
fig.update_layout(height=450)
draw(fig, 'platform_gdp_pct_russia')


# Fit indices
print(stats.round(3).to_markdown())


# Within vs between structural effects, side by side
platform_effects = results[
    (results['lval'] == 'platform') &
    (results['rval'].str.endswith(('_within', '_mean')))
].copy()

platform_effects['base_var'] = (
    platform_effects['rval']
    .str.replace('_within$', '', regex=True)
    .str.replace('_mean$', '', regex=True)
)
platform_effects['effect_type'] = platform_effects['rval'].apply(
    lambda x: 'within' if x.endswith('_within') else 'between'
)

pivoted = platform_effects.pivot(
    index='base_var', columns='effect_type',
    values=['Estimate', 'Std. Err', 'z-value', 'p-value'],
)
pivoted = pivoted.reindex(columns=['Estimate', 'Std. Err', 'z-value', 'p-value'], level=0)
pivoted = pivoted.reindex(columns=['within', 'between'], level=1)

# Flatten multi-index columns for markdown export
pivoted_flat = pivoted.copy()
pivoted_flat.columns = [f'{metric}_{effect}' for metric, effect in pivoted_flat.columns]
print(pivoted_flat.round(3).to_markdown())


# Fixed parameters have no inferential statistics.
for col in ['Estimate', 'Std. Err', 'z-value', 'p-value']:
    results[col] = pd.to_numeric(results[col], errors="coerce")
print(results.round(3).to_markdown(index=False))


# Combined start/end-of-panel percentile table for platform_gdp_pct
table_start = table_min.copy()
table_start['period'] = str(min_year)
table_end = table_max.copy()
table_end['period'] = str(max_year)

combined_table = pd.concat([table_start, table_end]).reset_index()
combined_table = combined_table.rename(columns={'index': 'percentile'})
print(combined_table.round(2).to_markdown(index=False))
