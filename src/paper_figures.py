"""Publication plots shared by the NCEMS and NOVO notebooks.

Sources are frozen analysis tables and the panel statistics from notebook 10.
The original design is documented in docs/plans/archive/paper_figure_Build_Specification.md.
No observations are inferred from aggregate intervals. A dot is always a recorded
value. Only the horizontal position inside a box group is jittered.
"""
from pathlib import Path
import csv
import hashlib
import json

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter
import numpy as np

HUMAN = "#DC143C"
AI = "#4A90E2"
SPREAD, RICH = "#08519C", "#6BAED6"
BLUES = ("#9ECAE1", "#4292C6", "#08519C")
INK, GRAY = "#222222", "#606060"
G = ("G-independent", "G-sequential-different", "G-persona")
R = ("R-independent", "R-focus-diverse")
ENC = ("specter2", "biolinkbert")
SCHEME = {"human": HUMAN, "ai": AI, "conditions": BLUES, "spread": SPREAD,
          "richness": RICH, "reference": GRAY, "text": INK}
STYLE = {"font.family": "DejaVu Sans", "font.size": 7, "text.color": INK,
         "axes.labelcolor": INK, "axes.edgecolor": INK, "axes.linewidth": .6,
         "xtick.color": INK, "ytick.color": INK, "xtick.labelsize": 6.8, "ytick.labelsize": 6.8,
         "pdf.fonttype": 42, "svg.fonttype": "none", "svg.hashsalt": "ncems-novo",
         "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
         "figure.facecolor": "white", "savefig.facecolor": "white"}
ORDER = ("abstracts reviews prompts richness groups neighbors held edges direction "
         "appraisals mention partsC partsV stanceC stanceV literature score fund pool "
         "reach chains primary heldB seqC seqV poolB fundB").split()
EXTRA = "wordC wordV length group_rates multiscale".split()
SHARED = {"abstracts","reviews","prompts","richness","groups","neighbors","held",
          "edges","direction","appraisals","mention","primary","heldB","group_rates","multiscale"}
NC_ONLY = {"partsC","stanceC","literature","score","seqC","wordC"}
LABELS = {
    "abstracts":"Proposal spread and effective richness",
    "reviews":"Spread of reviews of the same proposal", "prompts":"Proposal spread relative to independent Gemini",
    "richness":"Effective richness relative to human proposals", "groups":"Groups of similar proposals",
    "neighbors":"Proposal pairs at or below 0.95 similarity", "held":"Matching held-out human proposals",
    "edges":"AI matches by the number of similar human proposals", "direction":"Matches by starting set",
    "appraisals":"Spread of AI judgments relative to human judgments", "mention":"Reviews that mention methods",
    "partsC":"Spread by proposal component", "partsV":"Spread by proposal component",
    "stanceC":"Spread of praise and criticism", "stanceV":"Spread of praise and criticism",
    "literature":"Effective number of research areas", "score":"Reviewer scores and funding",
    "fund":"Similarity and funding", "pool":"Review spread within proposals and calls",
    "reach":"Human reviews with a similar review", "chains":"Sequential proposals in complete calls",
    "primary":"Independent AI relative to humans", "heldB":"Matching held-out human proposals",
    "seqC":"Sequential AI matches", "seqV":"Sequential AI matches", "poolB":"Review spread by text model",
    "fundB":"Similarity and funding by text model", "wordC":"Two-word phrase diversity",
    "wordV":"Distinct words in 50-word windows", "length":"Spread after matching length",
    "group_rates":"Groups per 100 matched proposals", "multiscale":"Excess close neighbors"}
# Panel-specific denominators. When eligibility varies, counts follow the plotted row order.
SAMPLES = {
    "abstracts": ("23 proposals per set", "56, 49, 56 calls"),
    "reviews": ("23 proposals", "56 calls"),
    "prompts": ("Gemini only", "49 and 56 calls"),
    "richness": ("1,000 draws of 23", "56, 49, 56 calls"),
    "groups": ("23 proposals per set", "49 calls"),
    "neighbors": ("23 proposals per set", "49 calls"),
    "held": ("9 held-out proposals", "909, 399, 909 held out"),
    "edges": ("23 proposals", "1,903 proposals in 49 calls"),
    "direction": ("23 per set", "49 calls"),
    "appraisals": ("21, 9, 23, 23, 23 proposals", "50, 37, 56, 42, 55 calls"),
    "mention": ("23 proposals", "56 calls"),
    "partsC": ("16 to 23 proposals",), "partsV": ("56 calls",),
    "stanceC": ("23 proposals",)*2, "stanceV": ("56 calls",)*2,
    "literature": ("23 proposals per set",), "score": ("8 funded, 6 unfunded",),
    "fund": ("1,903 proposals in 49 calls",), "fundB": ("49 calls",)*2,
    "pool": ("56 calls",), "poolB": ("56 calls",)*2, "reach": ("56 calls",),
    "chains": ("723 and 355 per set",), "primary": ("23 proposals", "37, 37, 56 calls"),
    "heldB": ("9 held-out proposals", "909, 399, 909 held out"),
    "seqC": ("9 held-out proposals",), "seqV": ("399 held out in 27 calls",),
    "multiscale": ("23 per set", "56, 49, 56 calls"),
    "group_rates": ("23 per set", "49 calls")}
AXES = {"prompts":"Spread relative to independent Gemini (1×)",
        "neighbors":"Pairs with similarity ≤ 0.95", "direction":"Share with a match in the other set",
        "mention":"Share of reviews discussing methods", "reach":"AI minus human match rate (percentage points)",
        "fund":"Funded proposal ranked higher by similarity", "score":"Funded proposal scored higher",
        "fundB":"Funded proposal ranked higher", "primary":"AI as a share of human diversity",
        "wordC":"AI as a share of human phrase diversity", "wordV":"AI minus human variety (percentage points)",
        "group_rates":"Groups per 100 matched proposals", "multiscale":"Human minus AI neighbor excess"}
for _k in ("held","heldB","seqC","seqV"):
    AXES[_k]="AI minus human match rate (points)"


def row_style(key, cat, j, panel=0):
    """Colors never change with dataset or encoder. Shape also identifies condition."""
    if cat in ("Human", "Human with AI match"):
        return HUMAN, "D"
    if key == "primary":
        return ((SPREAD,"o"), (RICH,"s"), (SPREAD,"^"))[j]
    if key in ("stanceC","stanceV"):
        return BLUES[panel], ("o","s")[j]
    if key in ("seqC","seqV","chains"):
        return BLUES[1], "s"
    if cat in ("Independent","Sequential","Persona","Varied focus","Prior proposals","Author profile"):
        i = {"Independent":0,"Sequential":1,"Persona":2,"Varied focus":1,
             "Prior proposals":1,"Author profile":2}[cat]
        return BLUES[i], ("o","s","^")[i]

    return SPREAD, "o"


def read_csv(path):
    with path.open(encoding="utf8") as f:
        yield from csv.DictReader(f)


class Evidence:
    """Load observed draws, individual proposal panels and NOVO call-level values."""
    def __init__(self, root, nv, panels, study=None):
        self.panels = panels
        if study!="NOVO":
            self.nc = json.loads((root/"results-NCEMS/figures/production/pooled_results.json").read_text())
        if study!="NCEMS":
            csv.field_size_limit(max(csv.field_size_limit(), 5000000))
            self.calls = {}
            self.bio_reviews = []
            for r in read_csv(nv/"tables/call_effects.csv"):
                if (r["encoder_key"]=="biolinkbert" and r["status"]=="supported" and
                    r["component"]=="whole" and r["stance"]=="whole" and r["condition"]==R[0]
                    and r["metric"]=="spread"):
                    self.bio_reviews.append(r)
                if (r["encoder_key"]=="specter2" and r["status"]=="supported" and
                    r["component"]=="whole" and r["stance"]=="whole" and
                    r["metric"] in ("spread","vendi_q1")):
                    self.calls.setdefault((r["condition"],r["metric"]),[]).append(r)
            self.geom = list(read_csv(nv/"tables/geometric_screening_call_effects.csv"))
            self.pooled = list(read_csv(nv/"tables/pooled_review_call_effects.csv"))
            self.target = [r for r in read_csv(nv/"coverage_funding_20261210/targets.csv") if r["encoder"]=="specter2"]
            self.fund = list(read_csv(nv/"coverage_funding_20261210/funding.csv"))

    def nc_row(self, task, cond, enc="specter2"):
        row, = [r for r in self.nc[task] if r["encoder_key"]==enc and r["condition"]==cond
                and r.get("component","whole")=="whole" and r.get("stance","whole")=="whole"]
        return row

    def raw_reviews(self, side):
        vals=[]
        for c in R:
            rows = self.nc_row("reviews",c)["targets"] if side==0 else self.calls[c,"spread"]
            assert len(rows)==(23,56)[side]
            vals.extend(np.array([float(v[source+"_value"]) for v in rows]) for source in ("human","ai"))
            ratios=[float(v["ratio"]) if side==0 else np.exp(float(v["effect"])) for v in rows]
            assert np.isclose(np.exp(np.mean(np.log(ratios))),self.panels['reviews']['panels'][side][2][R.index(c)][0])
        return vals

    def edges(self, side):
        if side==0:
            a=self.nc["all23_core_edge"]["specter2"]
            return np.array(a["local_density"])/22, 1-np.array(a["mean_miss_probability"])
        from collections import Counter
        counts=Counter(r["call"] for r in self.target)
        assert len(counts)==49 and len(self.target)==1903
        return (np.array([int(r["neighbors"])/(counts[r["call"]]-1) for r in self.target]),
                np.array([1-float(r["mean_ai_miss"]) for r in self.target]))

    def dots(self, key, side, j):
        """Empirical distributions. Check estimates against the source before drawing."""
        if key in ("held","heldB","seqC","seqV"):
            enc=ENC[j] if key.startswith("seq") else ENC[int(key=="heldB")]
            c=G[1] if key.startswith("seq") else G[j]
            if key=="seqC" or (key.startswith("held") and side==0):
                r=self.nc_row("coverage", c, enc)
                v=100*(r["human_miss_fraction"]-np.array(r["ai_miss_fraction"]["draws"]))
            else:
                v=[-100*float(r["effect"]) for r in self.geom if r["condition"]==c and r["encoder_key"]==enc]
        elif key in ("pool","poolB","reach"):
            c=R[j] if key=="reach" else R[0]
            metric="coverage" if key=="reach" else "spread"
            if key!="reach" and j==0:
                data=self.bio_reviews if side else self.calls[c,"spread"]
                v=[np.exp(float(r["effect"])) for r in data]
            else:
                v=[(100*float(r["effect"]) if key=="reach" else np.exp(float(r["effect"])))
                   for r in self.pooled if r["metric"]==metric and r["condition"]==c and r["encoder_key"]==ENC[side]]
        elif key in ("fund","fundB"):
            v=[float(r["auc"]) for r in self.fund if r["encoder"]==ENC[side]
               and r["group"]==("human",*G)[j]]
        else: return None
        v=np.array(v)
        value=self.panels[key]["panels"][side][2][j][0]
        m=np.exp(np.mean(np.log(v))) if key.startswith("pool") else np.mean(v)
        if not np.isclose(m,value): raise ValueError((key,side,j,len(v),m,value))
        return v


def _fmt(v,u):
    if v is None: return ""
    return {"%":f"{v*100:.1f}%", "pts":f"{v:+.1f}", "idx":f"{v:.2f}",
            "x":f"{v:.2f}×", "count":f"{v:.1f}"}[u].replace("-","−")


def _num(values,u):
    m,l,h=values
    if l is None:return _fmt(m,u)
    lo,hi=[_fmt(x,u).replace("%","").replace("×","") for x in (l,h)]
    return f"{_fmt(m,u)}  [{lo}, {hi}]"


def _ax(fig, left, bottom, width, height, grid="x"):
    ax=fig.add_axes([left,bottom,width,height])
    ax.tick_params(length=2,pad=2.2,width=.55)
    if grid: ax.grid(axis=grid,color="#E8E8E8",lw=.5)
    return ax


def _text(fig,x,y,text,size=7,align="left",bold=False,**kw):
    return fig.text(x,y,text,ha=align,va="center",size=size,weight="bold" if bold else "normal",**kw)


def _header(fig,x,w,title,n,letter):
    _text(fig,x,.934,(letter+"   " if letter else "")+title,9,bold=True)
    _text(fig,x+w,.934,n,6.8,"right",color=GRAY)


def _footer(fig,line,second=None):
    _text(fig,.5,.077 if second else .049,line,6.45,"center")
    if second: _text(fig,.5,.033,second,6.2,"center",color="#404040")


def _point(ax,y,v,c,shape):
    m,l,h=v
    if l is not None:
        ax.plot([l,h],[y,y],color=c,lw=1.8,zorder=4,solid_capstyle="round")
        ax.plot([l,h],[y,y],ls="",marker="|",markersize=4,mew=.8,color=INK,zorder=4)
    ax.scatter([m],[y],s=24,color=c,marker=shape,edgecolors=INK,lw=.55,zorder=5)


def _box(ax,x,v,c,rng,jitter=.15):
    ax.boxplot([v],positions=[x],widths=.51,manage_ticks=False,showfliers=False,
               patch_artist=True,boxprops=dict(facecolor=mpl.colors.to_rgba(c,.24),edgecolor=INK,lw=.7),
               medianprops=dict(color=INK,lw=1.1),whiskerprops=dict(color=GRAY,lw=.7),
               capprops=dict(color=GRAY,lw=.7))
    ax.scatter(x+rng.uniform(-jitter,jitter,len(v)),v,s=7 if len(v)<100 else 2.2,
               color=c,edgecolors=INK if len(v)<100 else "none",lw=.22,
               alpha=.79 if len(v)<100 else .15,zorder=2.8)
    ax.errorbar(x+.34,np.mean(v),yerr=np.std(v,ddof=1),marker="D",ms=2.7,color=INK,
                elinewidth=.72,capsize=1.6,lw=0,zorder=4)


def _summary_line(fig,x,w,y,category,values,p,unit="%"):
    _text(fig,x,y,category,6.35)
    _text(fig,x+.595*w,y,_num(values,unit),6.35,"center")
    _text(fig,x+w,y,p,6.35,"right")


def _span(n,i):
    return (.026+.5*i,.448) if n==2 else (.065,.87)


def _ref(ax,x):
    ax.axvline(x,color=GRAY,ls=(0,(4,3)),lw=.85,zorder=1.8)


def _guide(key):
    if key in ("held","heldB","seqC","seqV","reach"): return "0 = equal match rates. Positive values favor AI."
    if key in ("score","fund","fundB"):return "50% = chance. Ties count half."
    if key=="prompts":return "1× = independent Gemini."
    if key in ("wordV","multiscale"):return "0 = equal values."
    if key in ("direction","neighbors","mention","group_rates"):return ""
    return "100% = human level."


def _review(fig, ev, side,x,w):
    ax=_ax(fig,x+.064,.376,w-.078,.476,"y")
    rng=np.random.default_rng(490)
    vals=ev.raw_reviews(side)
    for j,(a,c) in enumerate(zip(vals,(HUMAN,BLUES[0],HUMAN,BLUES[1]))):
        _box(ax,[0,.97,2.45,3.42][j],a,c,rng)
    ax.set(xlim=(-.52,4.03),ylim=(0,.108),yticks=np.arange(0,.101,.025))
    ax.set_xticks([0,.97,2.45,3.42],["Human","Indep. AI","Human","Focus AI"])
    ax.set_ylabel("Mean review distance",labelpad=2)
    for j,c in enumerate(("Independent","Varied focus")):
        _summary_line(fig,x,w,.226-.066*j,c,ev.panels["reviews"]["panels"][side][2][j],ev.panels["reviews"]["ptext"][side][j])


def _distributions(fig,ev,key,side,x,w):
    lit=key=="literature"
    f=ev.panels[key]
    ax=_ax(fig,x+.058,.392,w-.074,.463,"y")
    rng=np.random.default_rng(52)
    if lit:
        benchmark=f["panels"][0][2][0][0]
        ax.axhline(benchmark,ls="--",color=GRAY,lw=.85)
        ax.scatter(0,benchmark,color=HUMAN,edgecolor=INK,lw=.55,marker="D",s=29,zorder=4)
    else:
        ax.axhline(1,ls="--",color=GRAY,lw=.85)
    for j,c in enumerate(G):
        if side==0:
            a=np.array(ev.nc_row("proposals",c)["regions" if lit else "vendi"]["draws"])
            assert len(a)==1000
        else:
            a=np.array([np.exp(float(r["effect"])) for r in ev.calls[c,"vendi_q1"]])
        avg=np.exp(np.log(a).mean()) if side else np.mean(a)
        assert np.isclose(avg,f["panels"][side][2][j+int(lit)][0])
        _box(ax,j+int(lit),a,BLUES[j],rng)
    if lit:
        ax.set(ylim=(0,10),ylabel="Effective areas")
        ax.set_xticks(range(4),f["cats"])
    else:
        ax.set(ylim=(.36,1.23),yticks=[.4,.6,.8,1,1.2])
        ax.yaxis.set_major_formatter(PercentFormatter(1,0))
        ax.set_ylabel("AI / human richness",labelpad=2)
        ax.set_xticks(range(3),f["cats"])
    ax.set_xlim(-.52,len(f["cats"])-.40)
    for j,cat in enumerate(f["cats"]):
        _summary_line(fig,x,w,.282-j*(.05 if lit else .062),cat,f["panels"][side][2][j],f["ptext"][side][j],f["unit"])


def _edges(fig,ev,side,x,w):
    ax=_ax(fig,x+.066,.438,w-.083,.424,"y")
    xvals,y=ev.edges(side)
    assert len(y)==(23,1903)[side] and xvals.min()>=0 and xvals.max()<=1
    ax.scatter(xvals,y,color=SPREAD,alpha=(.74 if not side else .19),
               s=(16 if not side else 4),lw=.2,edgecolors=INK if not side else "none")
    ax.set(xlim=(-.037,1.037),ylim=(-.074,1.074),yticks=[0,.5,1],xticks=[0,.25,.5,.75,1])
    ax.yaxis.set_major_formatter(PercentFormatter(1,0))
    ax.xaxis.set_major_formatter(PercentFormatter(1,0))
    ax.set_ylabel("AI match probability",labelpad=2)
    ax.set_xlabel("Share of other human proposals nearby",labelpad=2)
    f=ev.panels["edges"]
    for j,cat in enumerate(("Many neighbors","Middle third","Few neighbors")):
        _text(fig,x,.259-.057*j,cat,6.55)
        _text(fig,x+w,.259-.057*j,_num(f["panels"][side][2][j],"%"),6.55,"right")


def _groups(fig,ev,side,x,w):
    f=ev.panels["groups"]
    ax=_ax(fig,x+.045,.448,w-.062,.410,"y")
    styles=["-","--","-.",":"]
    for j,r in enumerate(f["series"][side][:4]):
        col=[HUMAN,*BLUES][j]
        ax.plot(r["xValues"],r["values"],color=col,ls=styles[j],lw=1.5,label=f["cats"][j])
        i=np.argmin(np.abs(np.array(r["xValues"])-.95))
        assert abs(r["xValues"][i]-.95)<.00001
        assert np.isclose(r["values"][i],f["panels"][side][2][j][0])
        ax.scatter(.95,r["values"][i],color=col,marker=("D","o","s","^")[j],edgecolor=INK,lw=.35,s=11,zorder=5)
    ax.set(xlim=(.696,1.004),ylim=(-1,25),yticks=range(0,26,5))
    ax.set_xticks(np.arange(.7,1.01,.05))
    ax.set_xlabel("Within-group similarity cutoff",labelpad=2)
    ax.set_ylabel("Mean groups",labelpad=2)
    _ref(ax,.95)
    for j,cat in enumerate(f["cats"]):
        fig.add_artist(Line2D([x,x+.029],[.281-.049*j]*2,transform=fig.transFigure,
                             lw=1.5,ls=styles[j],color=[HUMAN,*BLUES][j]))
        _summary_line(fig,x+.037,w-.037,.281-.049*j,cat,f["panels"][side][2][j],f["ptext"][side][j],"count")


def _dual(fig,ev,side,x,w):
    ax=_ax(fig,x+.089,.301,w-.278,.533)
    _ref(ax,1)
    ax.set(xlim=(0,1.08),ylim=(-.58,2.58))
    ax.set_yticks([2,1,0],ev.panels["abstracts"]["cats"])
    ax.set_xticks([0,.5,1])
    ax.xaxis.set_major_formatter(PercentFormatter(1,0))
    for j,c in enumerate(G):
        for which,(k,col,m) in enumerate((("abstracts",SPREAD,"o"),("richness",RICH,"s"))):
            y=2-j+(.226 if not which else -.226)
            q=ev.panels[k]
            v=q["panels"][side][2][j]
            _point(ax,y,v,col,m)
            yy=.301+.533*(y+.58)/3.16
            _text(fig,x+w-.173,yy+.017,_num(v,"%"),6.2)
            _text(fig,x+w-.173,yy-.021,q["ptext"][side][j],6.1,color=GRAY)
    ax.tick_params(axis="y",length=0)
    ax.set_xlabel("AI as a share of human diversity",labelpad=2)


def _forest(fig,ev,key,side,x,w,rng):
    f=ev.panels[key]
    u=f["unit"]
    left,high,step=f["scale"]
    cats=f["cats"]
    n=len(cats)
    samples=[ev.dots(key,side,j) for j in range(n)]
    labels={"Human with AI match":"Human to AI","AI with human match":"AI to human",
            "Proposal spread":"Prop. spread","Review spread":"Rev. spread"}
    markrows={"mention","neighbors","direction","group_rates"}
    single=w>.5
    if key in ("pool","poolB"):
        high=1.5
    if key in ("held","heldB","seqC","seqV","reach"):
        left,high,step=-100,100,50
    labelw=.137 if single else .101
    textw=.302 if single else .18
    bot,ht=.317,.518
    ax=_ax(fig,x+labelw,bot,w-labelw-textw,ht)
    gap=(high-left)*.035
    ax.set(xlim=(left-gap,high+gap),ylim=(-.5,n-.5))
    if key=="prompts":step=1
    if key=="multiscale":step=1
    if key in ("fundB","neighbors","mention","direction","appraisals","primary","poolB","stanceC","stanceV"):step=.5
    ticks=np.arange(left,high+.00001,step)
    if key=="prompts":ticks=[0,1,2,3]
    if key in ("held","heldB"):ticks=[-100,-50,0,50,100]
    ax.set_xticks(ticks)
    if u=="%":ax.xaxis.set_major_formatter(PercentFormatter(1,0))
    elif u=="x":ax.set_xticklabels([f"{a:g}×" for a in ticks])
    ax.set_yticks(range(n),[labels.get(c,c) for c in reversed(cats)])
    ax.tick_params(axis="y",length=0)
    ax.set_xlabel(AXES.get(key,"AI as a share of human spread"),labelpad=3,fontsize=6.65)
    if f["ref"] is not None:_ref(ax,f["ref"])
    for j,(cat,v) in enumerate(zip(cats,f["panels"][side][2])):
        y=n-j-1
        col,m=row_style(key,cat,j,side)
        if samples[j] is not None:
            a=samples[j]
            assert min(a)>=left-gap and max(a)<=high+gap,(key,min(a),max(a))
            ax.scatter(a,y+rng.uniform(-.215,.215,len(a)),s=5 if len(a)<100 else 2.5,
                       color=col,edgecolor=INK if len(a)<100 else "none",lw=.18,
                       alpha=.4 if len(a)<100 else .075,zorder=2)
        if key in markrows:
            ax.barh(y,v[0],color=col,alpha=.29,height=.42)
        _point(ax,y,v,col,m)
        ypos=bot+ht*(y+.5)/n
        test=f["ptext"][side][j]
        if single:
            _text(fig,x+w-textw+.014,ypos,_num(v,u),7.1)
            _text(fig,x+w,ypos,test,6.9,"right")
        else:
            _text(fig,x+w-textw+.012,ypos+(.018 if test else 0),_num(v,u),6.4)
            if test:_text(fig,x+w-textw+.012,ypos-.026,test,6.3,color="#404040")


def _notes(fig,key,f,sides):
    both=len(sides)==2
    nc=key in NC_ONLY or (key in SHARED and sides[0]==0)
    novo=key not in NC_ONLY and (key not in SHARED or sides[-1]==1)
    def parts(a,b):
        return "    ".join(s for s,ok in ((a,nc),(b,novo)) if ok)
    if key=="abstracts":
        handles=[Line2D([],[],marker=m,color=c,markeredgecolor=INK,markeredgewidth=.4,lw=1.35,
                         markersize=4,label=txt) for c,m,txt in
                 [(SPREAD,"o","Spread"),(RICH,"s","Effective richness"),(GRAY,"none","100% = human level")]]
        handles[-1].set_linestyle("--")
        fig.legend(handles=handles,loc="center",bbox_to_anchor=(.50,.147),frameon=False,ncol=3,fontsize=6.8)
        _text(fig,.5,.044,parts("NCEMS shows the middle 95% of 1,000 AI draws.","NOVO shows 95% CIs.")+"    Adjusted p vs. humans.   * p < 0.05",6.3,"center")
        return
    if key=="reviews":
        _footer(fig,"Boxes show the middle half. Diamonds show means ± SD. Dots represent "+parts("NCEMS proposals","NOVO calls").replace("    "," and ")+".",
                "Below each plot, AI spread relative to human spread with 95% CIs and adjusted p-values.   * p < 0.05")
        return
    if key=="richness":
        _footer(fig,parts("NCEMS dots show AI draws.","NOVO dots show calls.")+"    Boxes show the middle half. Diamonds show means ± SD. Dashed line = human level.",
                parts("NCEMS brackets show the middle 95% of draws.","NOVO brackets show 95% CIs.")+"    Adjusted p vs. humans.   * p < 0.05")
        return
    if key=="literature":
        _footer(fig,"The dashed line marks the human result. Dots show 1,000 matched AI samples per condition. Boxes show the middle half.",
                "Diamonds beside boxes show means ± SD. Brackets show the middle 95% of draws. Holm p vs. humans.   * p < 0.05")
        return
    if key=="edges":
        _footer(fig,"Each dot represents a human proposal. The rows summarize thirds of each call ranked by number of neighbors.",
                parts("NCEMS ranges reflect ties.","NOVO shows 95% CIs. Many vs. few neighbors, raw * p < 0.001."))
        return
    if key=="groups":
        _footer(fig,"At the dashed line, every pair within a group must exceed 0.95 similarity. Rows show mean group counts at this cutoff.",
                parts("NCEMS shows the middle 95% of draws.","NOVO shows 95% CIs.")+"    Holm p vs. humans.   * p < 0.05")
        return
    note={
      "held":parts("NCEMS dots show AI draws. Bars span the middle 95%.","NOVO dots show calls. Bars show 95% CIs."),
      "seqC":"Dots show 1,000 matched AI selections. Bars cover the middle 95% of selections. Descriptive only.",
      "seqV":"Dots show individual calls. Bars show 95% CIs. Raw p vs. equal match rates.",
      "direction":parts("NCEMS shows the middle 95% of draws.","NOVO shows 95% CIs. Difference between directions, Holm * p = 0.0044."),
      "prompts":parts("NCEMS estimates are descriptive.","NOVO bars show 95% CIs. Adjusted p vs. independent Gemini."),
      "score":"Bars show 95% stratified bootstrap CIs. Holm p compares rankings with shuffled funding labels.",
      "fund":"Dots show individual calls. Bars show 95% CIs. Holm p compares each ranking with chance across eight tests.",
      "pool":"Dots show individual calls. Bars show 95% CIs. Adjusted p vs. human spread.",
      "reach":"Dots show individual calls. Bars show 95% CIs. Adjusted p vs. equal match rates.",
      "primary":parts("NCEMS shows proposal draw ranges and a review CI.","NOVO shows 95% CIs and exact Holm tests."),
      "mention":parts("NCEMS shows observed rates.","NOVO shows 95% CIs.")+"    Holm p vs. humans.",
      "neighbors":parts("NCEMS shows the middle 95% of draws.","NOVO shows 95% CIs.")+"    Holm p vs. humans.",
      "chains":"Bars show 95% CIs. The first p-value is adjusted and the second is an unadjusted exact test against human spread.",
      "poolB":"Dots show individual calls. Bars show 95% CIs. Adjusted p vs. humans.",
      "partsC":"Intervals cover the middle 95% of 1,000 AI samples. Holm p vs. humans.",
      "wordC":"Intervals cover the middle 95% of 1,000 AI samples. Holm p vs. humans.",
      "wordV":"Intervals show 95% CIs. Raw p vs. humans.",
      "group_rates":parts("NCEMS shows the middle 95% of draws.","NOVO shows 95% CIs."),
      "multiscale":parts("NCEMS shows the middle 95% of draws.","NOVO shows 95% CIs and adjusted p-values.")+" Left of zero means more AI clustering.",
      "length":"95% CIs. The first p-value is adjusted and the second is unadjusted.",
    }
    note["heldB"]=note["held"]
    note["fundB"]=note["fund"]
    line=note.get(key,"Horizontal lines show 95% confidence intervals. Adjusted p-values compare AI with humans.")
    tail=_guide(key)
    if key.startswith("held"): tail+="    "+parts("NCEMS Holm p.","NOVO raw p.")
    if key=="primary" and nc:tail+="    NCEMS uses Holm tests."
    tests=[p for i in sides for p in f["ptext"][i]]
    if any("*" in p for p in tests):tail+="    * p < 0.05"
    _footer(fig,line,tail or None)


class PaperFigures:
    """Build comparison or single-study plates, leaving all inference upstream."""
    def __init__(self, root, nv, panels, out, study=None):
        self.study=study
        self.data=Evidence(root,nv,panels,study)
        self.out=Path(out)
        self.out.mkdir(exist_ok=True,parents=True)
        self.keys=[k for k in ORDER+EXTRA if (study is None or k in SHARED or (k in NC_ONLY)==(study=="NCEMS"))]
        self.registry={}

    def draw(self,key):
        f=self.data.panels[key]
        sides=list(range(len(f["panels"])))
        if key in SHARED and self.study: sides=[int(self.study=="NOVO")]
        fig=plt.figure(figsize=(17.8/2.54,2.84 if key in ("groups","reviews","richness","edges","abstracts","literature") else 2.59))
        rng=np.random.default_rng(91)
        for slot,side in enumerate(sides):
            x,w=_span(len(sides),slot)
            panel=f["panels"][side]
            cap=panel[0]
            n=SAMPLES.get(key,("", ""))[side]
            if len(sides)==1:cap+="    "+LABELS[key]
            elif key in ("stanceC","stanceV","poolB","fundB"):
                cap=("NCEMS" if key=="stanceC" else "NOVO")+"    "+cap
            _header(fig,x,w,cap,n,"AB"[slot] if len(sides)==2 else "")
            if key=="abstracts":_dual(fig,self.data,side,x,w)
            elif key=="groups":_groups(fig,self.data,side,x,w)
            elif key=="reviews":_review(fig,self.data,side,x,w)
            elif key in ("richness","literature"):_distributions(fig,self.data,key,side,x,w)
            elif key=="edges":_edges(fig,self.data,side,x,w)
            else:_forest(fig,self.data,key,side,x,w,rng)
        _notes(fig,key,f,sides)
        return fig

    @mpl.rc_context(STYLE)
    def save(self,key):
        if key not in self.keys: raise KeyError(key)
        fig=self.draw(key)
        try:
            for ext in ("png","pdf","svg"):
                fig.savefig(self.out/(key+"."+ext),dpi=400,metadata={"Creator":"NCEMS and NOVO manuscript notebooks"})
            self.registry[key]={"title":LABELS[key],"png_sha256":hashlib.sha256((self.out/(key+".png")).read_bytes()).hexdigest(),
                                "sources":[key,"richness"] if key=="abstracts" else [key]}
        finally:
            plt.close(fig)
        return self.out/(key+".png")

    @mpl.rc_context(STYLE)
    def finish(self):
        if set(self.keys)!=set(self.registry): raise ValueError(set(self.keys)-set(self.registry))
        with PdfPages(self.out/"manuscript_figures.pdf") as pdf:
            for key in self.keys:
                fig=self.draw(key)
                pdf.savefig(fig)
                plt.close(fig)
        (self.out/"figure_manifest.json").write_text(json.dumps(
            dict(study=self.study or "NCEMS and NOVO",palette=SCHEME,width_cm=17.8,png_dpi=400,
                 files={k:self.registry[k] for k in self.keys}),indent=2)+"\n")
        return self.out/"manuscript_figures.pdf"
