"""One-shot rewrite of report sections for the critical-review response."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
p = ROOT / "docs" / "report" / "team162report.tex"
s = p.read_text()


def rep(a: str, b: str, n: int = 1) -> None:
    global s
    if a not in s:
        raise SystemExit("MISSING: " + a[:100].replace("\n", " "))
    s = s.replace(a, b, n)


if "\\graphicspath" not in s:
    s = s.replace("\\begin{document}", "\\graphicspath{{figs/}{../poster/shots/}}\n\\begin{document}")

rep(
    "and adult-only venues are removed.",
    "and venues flagged adult-only by our rules are removed (a residual regex audit still finds about 2\\% suspicious names).",
)
rep(
    "and never list bars or other adult-only venues.",
    "and exclude venues our adult-only rules flag (with residual leakage acknowledged in Sec.~\\ref{sec:eval}).",
)
rep(
    "our application aims to make local outing recommendations more relevant to families.\n",
    """our application aims to make local outing recommendations more relevant to families.

\\textbf{Research questions.} RQ1: can weak supervision and public data produce reliable family-oriented POI labels under \\emph{independent} evaluation? RQ2: do family filters and weather-aware ranking improve recommendation quality versus simple baselines? RQ3: does an integrated visual interface make planning easier? We answer RQ1--RQ2 with new experiments below; RQ3 is illustrated with an annotated screenshot (a parent user study is future work).
""",
)
rep(
    "\\textbf{Gap:} no system combines child-age suitability learned from public data, live pediatric weather rules and travel-mode directions in one explainable interface.",
    "\\textbf{Gap / positioning.} Commercial maps (Google Maps), family list sites (ParentMap, Visit Seattle) and itinerary tools each cover part of the need: maps have coverage and routing but weak child filters; lists are trustworthy but small and static; itinerary planners optimize tours for adults. KidTrip aims to combine a labelled catalogue, weather re-ranking and routing in one view. We do not claim uniqueness against every commercial product; the contribution is the hybrid labelling pipeline and its evaluation.",
)
if "34{,}885" in s:
    rep("34{,}885", "34{,}986")

rep(
    "\\texttt{recommend\\_indoor} is true if the chance of rain, snow, storm, tornado or similar is $\\ge 50\\%$ (the forecast words only name the event), HI $\\ge 90^\\circ$F or WC $\\le 20^\\circ$F, and the reasons appear in a weather card.",
    "\\texttt{recommend\\_indoor} is true if the chance of precipitation (rain, snow, storm or similar wording) is $\\ge 50\\%$, HI $\\ge 90^\\circ$F or WC $\\le 20^\\circ$F. Severe-weather hazards are \\emph{not} treated as outing invitations; the rule is a comfort/safety preference for ordinary rain, heat and cold, using thresholds commonly cited in pediatric heat/cold guidance (NWS heat index / wind chill charts). The forecast is for the \\emph{viewer's} location. Reasons appear in a weather card.",
)
rep(
    "The supervised score is attached to each POI as a secondary signal.",
    "The supervised score is attached to each POI as a secondary signal but is \\emph{not} used in the default ranking today (a gap relative to the formal score in Sec.~2); ranking uses exposure, seasonality and rating only.",
)
rep(
    "The thresholds were not tuned on gold labels (Sec.~\\ref{sec:concl}).",
    "On the independent audit set a sweep of $0.30$--$0.70$ left hybrid macro-F1 unchanged, because category defaults already cover most audited places; the cut-offs matter only on the model-only subset and were not tuned on gold labels (Sec.~\\ref{sec:eval}).",
)
rep(
    "Numbered Python scripts (\\texttt{01}--\\texttt{27}) share one relevance module: \\texttt{23} writes the compact \\texttt{relevant/} folder, \\texttt{18} trains and applies the label models, \\texttt{19} builds the explorer files, and \\texttt{21}, \\texttt{22} and \\texttt{26} regenerate every number in Sec.~\\ref{sec:eda} and~\\ref{sec:eval}.",
    "Numbered Python scripts (\\texttt{01}--\\texttt{30}) share one relevance module: \\texttt{23} writes the compact \\texttt{relevant/} folder, \\texttt{18} trains and applies the label models, \\texttt{19} builds the explorer files, \\texttt{21}/\\texttt{22}/\\texttt{26} regenerate seed and app checks, and \\texttt{28}--\\texttt{30} rebuild the independent audit, scenario benchmark and closure sample used in Sec.~\\ref{sec:eval}.",
)

start = s.index("\\section{Evaluation}")
end = s.index("% =====================================================================\n\\clearpage")
new_eval = r"""\section{Evaluation}\label{sec:eval}
\subsection{Testbed and questions}
\textbf{Testbed.} Curated seeds (254 / 262 / 226 for exposure, age, seasonality); 8{,}978 weakly labelled businesses for family-friendliness; an \emph{independent} audit of 150 Seattle POIs stratified by label provenance and held out from seeds (script~\texttt{28}); 14 family outing scenarios with baselines B1--B5 (script~\texttt{29}); NWS chart points; a 100-POI closure sample (script~\texttt{30}). \textbf{Questions map to RQs.} RQ1: seed agreement vs.\ independent audit, ablation and thresholds. RQ2: scenario ranking vs.\ rating/distance baselines; weather sort correctness. RQ3: annotated interface walkthrough (no user study yet).

\subsection{Experiments and observations}
\textbf{RQ1a Seed agreement (circular upper bound).} Five-fold CV on seeds still shows the cascade beating single sources for exposure and seasonality (macro-F1 .86 / .52) while age stays weak (.39). Seasonality uses four classes, so the majority macro-F1 of .22 is expected (not a three-class .29). The cascade's .52 uses the review-enhanced LR (table LR without reviews .47; with reviews .54). These numbers measure agreement with the same heuristics that built the seeds, not true accuracy.

\textbf{RQ1b Independent audit (n=150).} Author labels from offline evidence (name, categories, description, features, review snippets), without consulting the cascade or the category-default table; a 30-row reviews-ablated second pass agreed on exposure, age and tier (self-agreement only; no second annotator). On exposure (n=117 scored), category defaults cover 75\% of places and are accurate when they fire (acc.\ .93, macro-F1 .74 given a prediction); the hybrid cascade reaches macro-F1 .54 (95\% CI [.43,.65]); the model alone is weak (macro-F1 .08). On age (n=106), hybrid macro-F1 is only .18---confirming that the single-label age task fails under independent labels. A confidence sweep $0.30$--$0.70$ did not change hybrid scores because defaults dominate. Full per-class tables and confusion matrices: \texttt{data/processed/ml/audit\_eval.md}.

\textbf{RQ1c Family-friendliness.} Seed-CV F1 remains deceptively high (lexicon .990, $k$-means $k{=}2$ .944 / $k{=}8$ .955, GMM .828, NMF .926, logistic / linear SVM .993 / .994). Held-out recall on 60 kid-friendly restaurants is only 40--45\% (LR / SVM). The older ``before vs.\ after relevance filter'' comparison mixed feature settings (truncated vs.\ all reviews) and is treated as confounded; we do not claim an isolated filter effect from that table.

\textbf{RQ1d Provenance and landmarks.} Of 34{,}986 classified relevant POIs ($5{,}376$ Seattle + $29{,}610$ outside), $\approx$78\% of exposure/age/season labels come from category defaults and $\approx$20--22\% from the model. The explorer catalogue is $34{,}986 - 2{,}712$ adult exclusions $- 93$ repeated ids $- 75$ merged listings $= 32{,}106$. Landmarks: 15/16 found; coverage is separate from correctness---Aquarium age=\emph{youth}, Space Needle season=\emph{winter}, Zoo missing. Adult filter: word-boundary + primary-category rules cut regex residuals from 11.8\% to 2.2\% (still not zero).

\textbf{RQ2 Scenario ranking (14 scenarios, author rubric 0--3, not blinded).} Mean P@10 / NDCG@10: B1 highest-rated .65 / .84; B2 nearest .66 / .86; B3 filtered .95 / .98; B4/B5 weather-aware .97 / .98. Filters drive most of the gain; B4 and B5 are identical because the family score is unused in ranking. The indoor share moving from 40\% to 100\% in the top-10 under unsafe weather is a \emph{correctness} check of the sort, not evidence of better recommendations. Inappropriate rate falls from $\approx$3.6\% (B1/B2) to 0\% (B4/B5) under the rubric.

\textbf{RQ3 Interface.} Figure~3 shows the explorer: weather card (7-day plan-for-day), filters, paged list and map/route. No timed user study was run; RQ3 remains qualitative.

\begin{center}
\includegraphics[width=\linewidth]{explorer_annotated.png}\\[2pt]
{\footnotesize Figure 3: Annotated explorer (simulated rainy day). Weather card and Indoor tags (1), filters including age (2), weather-ranked list (3), map and route (4).}
\end{center}

\textbf{Catalogue freshness.} On 100 random Seattle POIs, live Places status was permanently closed for 23\% (offline place\_details closed flags 18\%); the full catalogue's closed badge rate is $\approx$9\%. Recommendations can still surface stale venues until a top-$k$ live validation layer is added.

\textbf{Threats.} Single-annotator audit and author scenario rubric; seed circularity for RQ1a; Seattle-heavy seeds vs.\ statewide deployment; binary weather rule; family score unused in ranking.

% =====================================================================
\section{Conclusions and Discussion}\label{sec:concl}
\textbf{Summary.} This project shows it is feasible to build a family-oriented POI catalogue from heterogeneous public data and to couple it with an interactive, weather-aware explorer. A hybrid of curated seeds, category rules and lightweight text classifiers improves exposure labelling relative to individual methods on seed benchmarks, but independent audit scores are much lower and age suitability remains unsolved. Weakly supervised family-friendliness models can report F1 near .99 while recalling only 40--45\% of held-out kid-friendly restaurants---a caution about circular evaluation. Scenario tests suggest filters (and weather sorting when indoor is desired) beat rating- or distance-only baselines under an author rubric, yet that rubric is not a parent study.

\textbf{Limitations.} (1) Age labels: 95\% of Seattle places are \emph{mixed\_age}; preschool F1 is near zero. (2) Audit labels and scenario scores are single-author. (3) Thresholds $0.40$/$0.45$ are insensitive once defaults dominate. (4) Reviews end in 2021; live closed rate $\approx$23\% on a 100-POI sample. (5) Family score unused in ranking; no multi-label age model, live top-$k$ validation or parent user study.

\textbf{Lessons and future work.} Category rules carry most labelling work; ML helps mainly where defaults abstain, and that subset needs better evaluation. Next: multi-label age bands, use the family score in a multi-criteria ranker, validate top candidates live, and run a small parent study.

\textbf{Effort distribution.} Thi Linh Nga Nguyen 50\% (data, EDA, modeling, web, poster, report); Caroline Louisa Bell 25\% (data, report); Jacob Riedl 25\% (data, report).

"""
s = s[:start] + new_eval + s[end:]
p.write_text(s)
print("OK", p, "RQ1b" in s, "Figure 3" in s)
