import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
from mplsoccer import VerticalPitch
from statsbombpy import sb
import warnings
warnings.filterwarnings("ignore")

st.set_page_config(
    page_title="Shot Accuracy Dashboard",
    layout="wide",
    page_icon="⚽",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
[data-testid="stMetricValue"] { font-size: 2rem; color: #e8b84b; }
[data-testid="stMetricLabel"] { color: #aaa; }
.stDataFrame { border-radius: 8px; }
</style>
""", unsafe_allow_html=True)

st.title("⚽ Shot Accuracy Dashboard")
st.caption("Powered by StatsBomb Open Data — free event-level match data")

# ── Data loaders ──────────────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def get_competitions():
    comps = sb.competitions()
    # Keep well-known free competitions only
    keep = {2, 11, 37, 43, 49, 72}
    return comps[comps["competition_id"].isin(keep)].reset_index(drop=True)

@st.cache_data(show_spinner=False)
def get_matches(cid, sid):
    return sb.matches(competition_id=cid, season_id=sid)

@st.cache_data(show_spinner=False)
def get_shots(mid):
    events = sb.events(match_id=mid)
    shots = events[events["type"] == "Shot"].copy()
    if shots.empty:
        return shots
    shots["x"] = shots["location"].apply(lambda l: l[0] if isinstance(l, list) else None)
    shots["y"] = shots["location"].apply(lambda l: l[1] if isinstance(l, list) else None)
    return shots

# ── Sidebar controls ──────────────────────────────────────────────────────────

with st.sidebar:
    st.header("Filters")
    with st.spinner("Loading competitions…"):
        comps = get_competitions()

    labels = comps.apply(lambda r: f"{r['competition_name']} — {r['season_name']}", axis=1).tolist()
    sel = st.selectbox("Competition & Season", range(len(labels)), format_func=lambda i: labels[i])
    row = comps.iloc[sel]

    with st.spinner("Loading matches…"):
        matches = get_matches(int(row["competition_id"]), int(row["season_id"]))

    match_labels = matches.apply(
        lambda r: f"{r['home_team']} vs {r['away_team']}  ({r['match_date']})", axis=1
    ).tolist()
    m_sel = st.selectbox("Match", range(len(match_labels)), format_func=lambda i: match_labels[i])
    match_id = int(matches.iloc[m_sel]["match_id"])

    teams_in_match = []

with st.spinner("Loading shot data…"):
    shots = get_shots(match_id)

if shots.empty:
    st.warning("No shot data found for this match.")
    st.stop()

# ── Team filter ───────────────────────────────────────────────────────────────

with st.sidebar:
    teams = sorted(shots["team"].dropna().unique().tolist())
    team_choice = st.radio("Team", ["Both"] + teams)

sf = shots if team_choice == "Both" else shots[shots["team"] == team_choice]

match_row = matches.iloc[m_sel]
st.markdown(f"### {match_row['home_team']} vs {match_row['away_team']}")
st.markdown(f"**{match_row['match_date']}**")

# ── KPIs ──────────────────────────────────────────────────────────────────────

total      = len(sf)
on_target  = sf["shot_outcome"].isin(["Goal", "Saved", "Saved To Post"]).sum() if "shot_outcome" in sf else 0
goals      = (sf["shot_outcome"] == "Goal").sum() if "shot_outcome" in sf else 0
xg         = sf["shot_statsbomb_xg"].sum() if "shot_statsbomb_xg" in sf.columns else 0
accuracy   = on_target / total * 100 if total else 0
conversion = goals / total * 100 if total else 0

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Shots", total)
c2.metric("On Target", int(on_target))
c3.metric("Goals", int(goals))
c4.metric("Accuracy", f"{accuracy:.0f}%")
c5.metric("Conversion", f"{conversion:.0f}%")
c6.metric("Total xG", f"{xg:.2f}")

st.divider()

# ── Shot map + outcomes ───────────────────────────────────────────────────────

left, right = st.columns(2)

with left:
    st.subheader("Shot Map")
    pitch = VerticalPitch(
        pitch_type="statsbomb", half=True,
        pitch_color="#0e1117", line_color="#555"
    )
    fig, ax = pitch.draw(figsize=(6, 5), constrained_layout=True)
    fig.patch.set_facecolor("#0e1117")

    xg_col = "shot_statsbomb_xg" if "shot_statsbomb_xg" in sf.columns else None
    non_g = sf[sf["shot_outcome"] != "Goal"] if "shot_outcome" in sf.columns else sf
    goal_df = sf[sf["shot_outcome"] == "Goal"] if "shot_outcome" in sf.columns else pd.DataFrame()

    pitch.scatter(
        non_g["x"], non_g["y"],
        s=non_g[xg_col] * 900 + 30 if xg_col else 80,
        c="#4a90d9", alpha=0.65, ax=ax, label="Shot"
    )
    if not goal_df.empty:
        pitch.scatter(
            goal_df["x"], goal_df["y"],
            s=goal_df[xg_col] * 900 + 80 if xg_col else 150,
            c="#e8b84b", marker="*", zorder=5, ax=ax, label="Goal"
        )
    ax.legend(facecolor="#0e1117", labelcolor="white", fontsize=8, loc="lower left")
    st.pyplot(fig)
    plt.close()

with right:
    st.subheader("Shot Outcomes")
    if "shot_outcome" in sf.columns:
        oc = sf["shot_outcome"].value_counts()
        fig2, ax2 = plt.subplots(figsize=(6, 4))
        fig2.patch.set_facecolor("#0e1117")
        ax2.set_facecolor("#0e1117")
        palette = ["#e8b84b", "#4a90d9", "#e74c3c", "#2ecc71", "#9b59b6", "#aaa"]
        bars = ax2.barh(oc.index, oc.values, color=palette[: len(oc)])
        ax2.set_xlabel("Count", color="white")
        ax2.tick_params(colors="white")
        for sp in ax2.spines.values():
            sp.set_visible(False)
        for bar, v in zip(bars, oc.values):
            ax2.text(bar.get_width() + 0.15, bar.get_y() + bar.get_height() / 2,
                     str(v), va="center", color="white", fontsize=9)
        st.pyplot(fig2)
        plt.close()

st.divider()

# ── Player table ──────────────────────────────────────────────────────────────

st.subheader("Player Breakdown")
if "player" in sf.columns and "shot_outcome" in sf.columns:
    ps = sf.groupby("player").agg(
        Shots=("shot_outcome", "count"),
        Goals=("shot_outcome", lambda x: (x == "Goal").sum()),
        On_Target=("shot_outcome", lambda x: x.isin(["Goal", "Saved", "Saved To Post"]).sum()),
    ).reset_index()
    if xg_col:
        xg_p = sf.groupby("player")[xg_col].sum().reset_index(name="xG")
        ps = ps.merge(xg_p, on="player")
        ps["xG"] = ps["xG"].round(2)
    ps["Accuracy%"]   = (ps["On_Target"] / ps["Shots"] * 100).round(1)
    ps["Conversion%"] = (ps["Goals"] / ps["Shots"] * 100).round(1)
    ps = ps.sort_values("Shots", ascending=False)
    st.dataframe(ps, use_container_width=True, hide_index=True)

st.divider()

# ── Body part + technique ─────────────────────────────────────────────────────

ca, cb = st.columns(2)

with ca:
    st.subheader("Body Part")
    if "shot_body_part" in sf.columns:
        bp = sf["shot_body_part"].value_counts()
        fig3, ax3 = plt.subplots(figsize=(5, 4))
        fig3.patch.set_facecolor("#0e1117")
        ax3.set_facecolor("#0e1117")
        pie_colors = ["#e8b84b", "#4a90d9", "#e74c3c", "#2ecc71"]
        wedges, texts, autos = ax3.pie(
            bp.values, labels=bp.index, autopct="%1.0f%%",
            colors=pie_colors[: len(bp)], textprops={"color": "white"}
        )
        for a in autos:
            a.set_color("#111")
        st.pyplot(fig3)
        plt.close()

with cb:
    st.subheader("Shot Technique")
    if "shot_technique" in sf.columns:
        tech = sf["shot_technique"].value_counts()
        fig4, ax4 = plt.subplots(figsize=(5, 4))
        fig4.patch.set_facecolor("#0e1117")
        ax4.set_facecolor("#0e1117")
        palette2 = ["#e8b84b", "#4a90d9", "#e74c3c", "#2ecc71", "#9b59b6", "#aaa"]
        ax4.barh(tech.index, tech.values, color=palette2[: len(tech)])
        ax4.set_xlabel("Count", color="white")
        ax4.tick_params(colors="white")
        for sp in ax4.spines.values():
            sp.set_visible(False)
        st.pyplot(fig4)
        plt.close()

st.divider()

# ── xG vs Goals timeline ──────────────────────────────────────────────────────

st.subheader("Cumulative xG vs Goals")
if xg_col and "minute" in sf.columns:
    tl = sf.sort_values("minute").copy()
    tl["cum_xg"]    = tl[xg_col].cumsum()
    tl["cum_goals"] = (tl["shot_outcome"] == "Goal").astype(int).cumsum()

    fig5, ax5 = plt.subplots(figsize=(10, 3))
    fig5.patch.set_facecolor("#0e1117")
    ax5.set_facecolor("#0e1117")
    ax5.plot(tl["minute"], tl["cum_xg"],    color="#4a90d9", lw=2, label="Cumulative xG")
    ax5.step(tl["minute"], tl["cum_goals"], color="#e8b84b", lw=2, label="Actual Goals", where="post")
    ax5.set_xlabel("Minute", color="white")
    ax5.set_ylabel("Value", color="white")
    ax5.tick_params(colors="white")
    ax5.legend(facecolor="#0e1117", labelcolor="white")
    for sp in ax5.spines.values():
        sp.set_edgecolor("#333")
    st.pyplot(fig5)
    plt.close()

st.caption("Data: StatsBomb Open Data · Built with Streamlit + mplsoccer")
