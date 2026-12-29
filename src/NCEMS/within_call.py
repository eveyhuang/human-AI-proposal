"""Exploratory within-call tests. Read the production archive without changing it."""
from collections import Counter, defaultdict
from pathlib import Path
import csv, hashlib, itertools, json, re
import numpy as np
from scipy.stats import wilcoxon
from .pooled_figures import _vectors, _array_records
from .inference import _adjust

S,B = 'specter2','biolinkbert'
GI,GS,GP = 'G-independent','G-sequential-different','G-persona'
RI,RF,RP = 'R-independent','R-focus-diverse','R-persona'
PARTS = ['research_question','hypothesis','methods','datasets','contribution']
CFG = 'configs/ncems/within_call_20261214.json'


def read(path):
    return json.loads(Path(path).read_text())


def write(path,value):
    path.write_text(json.dumps(value,indent=2,allow_nan=False,default=lambda x:x.item())+'\n')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def one(rows, **query):
    matches = [r for r in rows if all(r[k]==v for k,v in query.items())]
    assert len(matches)==1,query
    return matches[0]


class Inputs:
    def __init__(self,root):
        root=Path(root)
        self.cfg=cfg=read(root/CFG)
        run,version=cfg['study'],cfg['analysis_version']
        self.p=root/'data/NCEMS-data/prepared'/version/run
        self.prod=root/'results-NCEMS/figures/production'
        self.run=root/'results-NCEMS/NCEMS'/run/version
        self.out=self.run/'within_call_20261214'
        self.out.mkdir(exist_ok=True)
        self.raw=read(self.prod/'pooled_results.json')
        assert self.raw['metadata']['run_id']==run and self.raw['metadata']['analysis_version']==version
        self.registry=read(self.prod/'sampling_registry.json')
        self.generated=root/'data/NCEMS-data/generated'/run
        self.human={r['sample_uid']:r['cohort'] for r in read(self.p/'biolinkbert/proposals/proposal_master.json') if r['origin']=='human'}
        assert len(self.human)==23 and len(set(self.human.values()))==2

    def rng(self,key):
        seed=hashlib.sha256(f"{self.cfg['seed']}:{key}".encode()).digest()
        return np.random.default_rng(int.from_bytes(seed[:8],'little'))

    def profile_map(self):
        z=[r for r in read(self.generated/'inputs.json')['persona_assignments'] if r['task']=='proposal']
        profiles={a['slot']:a['proposal_uid'] for a in z if a['eligible']}
        assert len({a['profile_id'] for a in z})==len(profiles)==23 and set(profiles.values())==set(self.human)
        data=read(self.p/'biolinkbert/proposals/proposal_master.json')
        ids={r['sample_uid']:profiles[r['slot_index']] for r in data if r.get('condition')==GP}
        assert len(ids)==60 and set(ids.values())==set(self.human)
        return ids


def allocation(inputs,panel,group,key):
    """Permute texts over fixed positions. Row zero is the observed allocation."""
    humans,ai=panel['human_ids'],panel['ai_pool_ids']
    slots=len(humans)+len(ai)
    rng=inputs.rng(key)
    x=np.tile(np.arange(slots,dtype=np.int32),(inputs.cfg['permutations']+1,1))
    if group==GP:
        by_id=inputs.profile_map()
        blocks=[[k]+[i+len(humans) for i,u in enumerate(ai) if by_id[u]==h] for k,h in enumerate(humans)]
        assert all(len(b)>=2 for b in blocks)
    else:
        assert group==GI
        blocks=[list(range(slots))]
    for b in blocks:
        x[1:,b]=rng.permuted(x[1:,b],axis=1)
    idx=np.asarray(panel['ai_panel_indices'],int)
    assert idx.shape==(1000,len(humans)) and (np.diff(np.sort(idx,axis=1),axis=1)>0).all()
    return x[:,:len(humans)],x[:,len(humans):],idx


def perm_record(key,family,cond,enc,h,ai,expected,log=False):
    actual=ai[0]/h[0] if log else ai[0]-h[0]
    assert np.isclose(actual,expected,atol=1e-8,rtol=1e-7),(key,actual,expected)
    stat=abs(np.log(ai/h)) if log else abs(ai-h)
    hits=int(np.sum(stat[1:]>=stat[0]-1e-11))
    return dict(key=key,family=family,condition=cond,encoder=enc,effect=actual,
                unit="ratio" if log else "difference",method="profile permutation" if cond==GP else "proposal permutation",
                permutations=len(stat)-1,exceedances=hits,p=(hits+1)/len(stat))


def weight_stat(matrix,h,a,ix):
    # Pair frequencies in the registry reproduce the exact average across all panels.
    i,j=np.triu_indices(h.shape[1],1)
    counts=np.zeros((a.shape[1],a.shape[1]))
    np.add.at(counts,(ix[:,i],ix[:,j]),1)
    ii,jj=np.nonzero(counts)
    w=counts[ii,jj]/counts.sum()
    return matrix[h[:,i],h[:,j]].mean(1),np.concatenate([matrix[b[:,ii],b[:,jj]]@w for b in np.array_split(a,30)])


def batch_vendi(gram,selected):
    w=np.linalg.eigvalsh(gram[selected[:,:,None],selected[:,None,:]]/selected.shape[1])
    w[w<=1e-12]=1
    return np.exp(-(w*np.log(w)).sum(1))


def proposal_whole(root,enc,cond):
    d=Inputs(root)
    rec=one(d.raw["proposals"],encoder_key=enc,condition=cond,component="whole")
    reg=d.registry[rec["support_key"]]
    h,a,ix=allocation(d,reg,cond,cond+"whole")
    vec={r["sample_uid"]:r["vector"] for r in _vectors(d.p/enc/"proposals/embeddings.json","proposals") if r["component"]=="whole"}
    x=np.stack([vec[uid] for uid in reg["human_ids"]+reg["ai_pool_ids"]])
    gram=np.clip(x@x.T,-1,1)
    hs,ai=weight_stat(1-gram,h,a,ix)
    rows=[perm_record(f"spread.{enc}.{cond}","whole",cond,enc,hs,ai,rec["spread"]["mean"],True)]
    hv=batch_vendi(gram,h)
    av=np.empty(len(a))
    for k in range(0,len(a),4):
        sample=a[k:k+4,ix]
        av[k:k+4]=batch_vendi(gram,sample.reshape(-1,23)).reshape(len(sample),-1).mean(1)
    rows.append(perm_record(f"vendi.{enc}.{cond}","whole",cond,enc,hv,av,rec["vendi"]["mean"],True))
    return rows


def selected_means(func,h,a,ix,batch=50):
    """Evaluate a per-set metric over the same 1,000 panels for every labeling."""
    out=np.empty(len(a))
    for k in range(0,len(a),batch):
        sel=a[k:k+batch,ix]
        out[k:k+batch]=func(sel.reshape(-1,h.shape[1])).reshape(len(sel),-1).mean(1)
    return func(h),out


def word_count(texts,ids,h,a,ix):
    # A token pair with one source can be scored via the frequency of that slot.
    # For pairs in multiple texts, a bit mask gives the exact union of panels.
    occ=defaultdict(list)
    for j,u in enumerate(ids):
        tokens=re.findall(r"[a-z0-9]+(?:'[a-z]+)?",texts[u].lower())[:128]
        assert len(tokens)==128
        for pair in set(zip(tokens,tokens[1:])):
            occ[pair].append(j)
    bags=Counter(tuple(v) for v in occ.values())
    masks=[(1<<1000)-1]*h.shape[1]
    masks += [sum(1<<int(j) for j in np.flatnonzero((ix==i).any(1))) for i in range(a.shape[1])]
    bit_count=getattr(int,'bit_count',lambda x:bin(x).count("1"))
    hm=np.zeros(len(h)); am=hm.copy()
    for k,row in enumerate(np.column_stack((h,a))):
        slots=np.argsort(row)
        active=[0 if z<h.shape[1] else masks[z] for z in slots]
        for group,count in bags.items():
            hit=0
            for i in group:
                hit |= active[i]
            hm[k]+=count*any(active[i]==0 for i in group)
            am[k]+=count*bit_count(hit)
    return hm,am/1000


def proposal_detail(root):
    d=Inputs(root)
    inv=d.run/"idea_inventory_20261201"
    def focus(file):
        with open(inv/file) as stream:
            return [r for r in csv.DictReader(stream) if r["encoder"]==S and r["view"]=="whole" and float(r["threshold"])==.95]
    clusters={r['sample_uid']:r['cluster'] for r in focus('cluster_membership.csv')}
    summary=focus('selected_counts.csv')
    with open(d.prod/'reported_literature_assignments.csv') as f:
        regions={r['sample_uid']:r['reported_region'] for r in csv.DictReader(f) if r['encoder']==S}
    texts={r['sample_uid']:r['text'] for r in _array_records(d.p/'biolinkbert/proposals/representations.json') if r['component']=='whole'}
    rows=[]
    for enc in (S,B):
        vec={(r['component'],r['sample_uid']):r['vector'] for r in _vectors(d.p/enc/'proposals/embeddings.json','proposals')}
        for cond in (GI,GP):
            def add(test,x,y,expected,log=False):
                rec=perm_record(f"{test}.{enc}.{cond}",'proposal_detail',cond,enc,x,y,expected,log)
                rows.append(rec)
            # Hold calibration and test sets fixed. Profiles outside the eight
            # reference applicants have no human reference slot to exchange.
            ref=one(d.raw["coverage"],encoder_key=enc,condition=cond)
            reg=d.registry[ref['support_key']].copy()
            reg["human_ids"]=ref["partition"]["H"]
            h,a,ix=allocation(d,reg,cond,cond+'held')
            z=np.stack([vec['whole',u] for u in reg['human_ids']+reg['ai_pool_ids']])
            target=np.stack([vec['whole',u] for u in ref['partition']['T']])
            matches=(1-z@target.T)<=ref['threshold']
            x,y=selected_means(lambda sel:matches[sel].any(axis=1).mean(1),h,a,ix)
            add('held',x,y,ref['human_miss_fraction']-ref['ai_miss_fraction']['mean'])
            if enc==B:
                continue
            for part in (['whole']+PARTS if cond==GI else ['whole']):
                rec=one(d.raw['proposals'],encoder_key=enc,condition=cond,component=part)
                reg=d.registry[rec['support_key']]
                h,a,ix=allocation(d,reg,cond,cond+part)
                ids=reg['human_ids']+reg['ai_pool_ids']
                z=np.stack([vec[part,u] for u in ids])
                gram=np.clip(z@z.T,-1,1)
                if part!='whole':
                    x,y=weight_stat(1-gram,h,a,ix)
                    add(part,x,y,rec['spread']['mean'],True)
                    continue
                x,y=weight_stat((gram<=.95).astype(float),h,a,ix)
                ii,jj=np.triu_indices(23,1)
                sel=a[0][ix]
                expected=(gram[sel[:,ii],sel[:,jj]]<=.95).mean()-(gram[ii,jj]<=.95).mean()
                add('pairs',x,y,expected)
                codes=np.unique([clusters[u] for u in ids],return_inverse=True)[1]
                def count(sel):
                    return 1+(np.diff(np.sort(codes[sel],axis=1),axis=1)!=0).sum(1)
                x,y=selected_means(count,h,a,ix)
                r=one(summary,condition=cond)
                add('groups',x,y,float(r["ai_matched_mean"])-float(r["human_clusters"]))
                codes=np.unique([regions[u] for u in ids],return_inverse=True)[1]
                def richness(sel):
                    val=codes[sel]
                    return 23**2/sum((val==k).sum(1)**2 for k in set(codes))
                x,y=selected_means(richness,h,a,ix)
                add('literature',x,y,rec['regions']['mean']-rec['human_regions'])
                x,y=word_count(texts,ids,h,a,ix)
                add('word',x,y,rec['lexical']['mean'],True)
    assert len(rows)==17
    return rows


def selection_counts(d):
    rows=[]
    for r in d.raw["proposals"]:
        for metric in ('spread','vendi'):
            z=np.array(r[metric]['draws'])
            assert len(z)==1000
            rows.append(dict(encoder=r['encoder_key'],condition=r['condition'],component=r['component'],
                             metric=metric,n=r['matched_n'],pool=r['pool_n'],draws=len(z),
                             estimate=z.mean(),lo=np.quantile(z,.025),hi=np.quantile(z,.975),
                             reached_human=int((z>=1).sum())))
    return rows


def sign_p(x):
    """Exact two-sided sign flip on the sum, via two small sets of signed sums."""
    def signs(z):
        sums=np.zeros(1)
        for v in z:
            sums=np.r_[sums+v,sums-v]
        return sums
    x=np.array(x,float)
    cut=abs(x.sum())-1e-11
    if cut<=0:
        return 1.
    left=signs(x[:len(x)//2])
    right=np.sort(signs(x[len(x)//2:]))
    upper=(len(right)-np.searchsorted(right,cut-left,side='left')).sum()
    return float(min(1,2*upper/(len(left)*len(right))))


def resample(strata,rng,draws):
    groups=defaultdict(list)
    for i,c in enumerate(strata):
        groups[c].append(i)
    return np.column_stack([rng.choice(v,size=(draws,len(v))) for v in groups.values()])


def review_tests(d):
    # A reviewer number is meaningful within a panel only. Do not manufacture links.
    review=read(d.p/'biolinkbert/reviews/review_master.json')
    people=[r for r in review if r['origin']=='human']
    assert len(people)==85 and {r['reviewer_identity_scope'] for r in people}=={'target_local_slot'}
    results=[]
    def add(key,cond,enc,z,delta,original=None,ratio=True,family='review_detail'):
        ids=sorted(z)
        v=np.array([z[i] for i in ids])
        cohorts=[d.human[i] for i in ids]
        change=np.array([delta[i] for i in ids])
        assert np.isfinite(v).all()
        transform=np.exp if ratio else np.asarray
        estimate=float(transform(v.mean()))
        if original is not None:
            assert np.isclose(estimate,original), (key,estimate,original)
        ix=resample(cohorts,d.rng(key),d.cfg['bootstrap'])
        ci=np.quantile(transform(v[ix].mean(1)),[.025,.975])
        # Signed ranks on the untransformed paired differences, as in v2.
        rankp=wilcoxon(change,zero_method='wilcox',alternative='two-sided',method='auto').pvalue if np.count_nonzero(change)>0 else 1
        blocks=[v[np.array(cohorts)==c].sum() for c in sorted(set(cohorts))]
        results.append(dict(key=key,condition=cond,encoder=enc,family=family,method='exact paired sign flip',
                        unit='ratio' if ratio else 'difference',n=len(v),effect=estimate,ci_lo=ci[0],ci_hi=ci[1],
                        p=sign_p(v),below=int((v<0).sum()),ties=int((v==0).sum()),
                        wilcoxon_p=float(rankp),cohort_block_p=sign_p(blocks),cohort_blocks=len(blocks),
                        cohort_effects={c:float(transform(v[np.array(cohorts)==c].mean())) for c in sorted(set(cohorts))}))
    by={}
    for r in d.raw['reviews']:
        e,c,part,stance=(r[k] for k in ('encoder_key','condition','component','stance'))
        main=part==stance=='whole'
        if not main and not (e==S and ((part in PARTS and c==RI) or (stance in ('strength','weakness') and c in (RI,RF)))):
            continue
        t={s['target_uid']:s for s in r['targets'] if s['ratio'] and s['ratio']>0}
        assert len(t)==r['target_n']
        z={i:np.log(s['ratio']) for i,s in t.items()}
        delta={i:s['ai_value']-s['human_value'] for i,s in t.items()}
        view='whole' if main else (part if part!='whole' else stance)
        add(f'review.{view}.{e}.{c}',c,e,z,delta,r['ratio'],family='whole' if main and c==RI else 'review_detail')
        by[view,e,c]=z
    def contrast(a,b,key,cond):
        z={i:a[i]-b[i] for i in a.keys() & b.keys()}
        add(key,cond,S,z,z)
    for c in (RI,RF):
        contrast(by['weakness',S,c],by['strength',S,c],'criticism_vs_praise.'+c,c)
    contrast(by['whole',S,RF],by['whole',S,RI],'focus_vs_independent',RF)
    def mention(c):
        item=one(d.raw['attention'],condition=c,component='methods')
        return {s['target_uid']:s['present']/s['resolved'] for s in item['targets'] if s['resolved']}
    human=mention(None)
    for c in (RI,RF):
        ai=mention(c)
        assert ai.keys()==human.keys()
        z={i:ai[i]-human[i] for i in human}
        add('mention.'+c,c,'text',z,z,ratio=False)
    assert len(results)==20
    return results


def exact_auc(matrix,labels,cohorts):
    # Mean pair credit over the fixed joint panel selections, ties worth 1/2.
    # One shared allocation for all panels avoids treating 2,000 draws as data.
    groups=defaultdict(list)
    for j,c in enumerate(cohorts):
        groups[c].append(j)
    npos=int(labels.sum())
    den=npos*(len(labels)-npos)
    def score(idx):
        return matrix[np.ix_(idx,np.setdiff1d(np.arange(len(labels)),idx))].sum()/den
    obs=score(np.flatnonzero(labels))
    choices=[list(itertools.combinations(ix,int(labels[ix].sum()))) for ix in groups.values()]
    null=np.array([score(np.array(sum(t,()))) for t in itertools.product(*choices)])
    p=min(1.,2*min(np.mean(null>=obs-1e-11),np.mean(null<=obs+1e-11)))
    return obs,float(p),len(null)


def funding_tests(d):
    out=[]
    for row in d.raw['scores']:
        panels=row['panels']
        ids=[r['target_uid'] for r in panels]
        y=np.array([r['funded'] for r in panels],bool)
        cohort=[d.human[i] for i in ids]
        if not out:
            fixed=ids,y
            boot=resample(list(zip(cohort,y.tolist())),d.rng("funded"),d.cfg['bootstrap'])
            pos,neg=[boot[:,y[boot[0]]==g] for g in [True,False]]
            assert y[pos].all() and not y[neg].any()
        assert ids==fixed[0] and np.array_equal(y,fixed[1]) and (len(y),int(y.sum()))==(14,8)
        choices=np.array(row['joint_panel_indices'])
        ai=np.column_stack([np.array(r['ai_panel_score_means'])[choices[:,i]] for i,r in enumerate(panels)])
        sources=[(row['condition'],ai,row['ai_auc']['mean'])]
        if not out:
            sources.insert(0,('human',np.array([[r['human_score'] for r in panels]]),row['human_auc']))
        for source,scores,saved in sources:
            diff=scores[:,:,None]-scores[:,None,:]
            credit=((diff>0)+.5*(diff==0)).mean(0)
            auc,p,n=exact_auc(credit,y,cohort)
            _,global_p,all_n=exact_auc(credit,y,[0]*len(y))
            assert np.isclose(auc,saved,atol=1e-10) and (n,all_n)==(462,3003)
            ci=np.quantile(credit[pos[:,:,None],neg[:,None,:]].mean((1,2)),[.025,.975])
            out.append(dict(key='funding.'+source,encoder='scores',condition=source,method='exact funding labels by cohort',
                            n=len(y),effect=auc,unit='AUC',ci_lo=ci[0],ci_hi=ci[1],p=p,
                            permutations=n,unrestricted_p=global_p,unrestricted_assignments=all_n,family='funding'))
    return out


def run_whole(root):
    from concurrent.futures import ProcessPoolExecutor
    jobs = [(enc,g) for enc in [S,B] for g in [GI,GP]]
    with ProcessPoolExecutor(max_workers=4) as pool:
        tasks = [pool.submit(proposal_whole, str(root),e,g) for e,g in jobs]
        return [row for task in tasks for row in task.result()]



def save_csv(path, rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with path.open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=keys)
        writer.writeheader()
        for row in rows:
            writer.writerow({k:json.dumps(v,sort_keys=True) if isinstance(v,dict) else v for k,v in row.items()})


def finalize(root, proposals, reviews, funding):
    """Apply corrections only after all rows are present, including null results."""
    d=Inputs(root)
    results=[r.copy() for r in proposals+reviews+funding]
    assert len({r['key'] for r in results})==len(results)==49
    assert not any(r['condition']==GS for r in results)
    for name, n in dict(whole=10,proposal_detail=17,review_detail=18,funding=4).items():
        group=[r for r in results if r['family']==name]
        assert len(group)==n and name in d.cfg['families']
        adj=_adjust([r['p'] for r in group],'holm')
        for r,p in zip(group,adj):
            r.update(p_holm=p,family_size=n,significant=bool(p<d.cfg['alpha']))
    counts=selection_counts(d)
    save_csv(d.out/'within_call_tests.csv',results)
    save_csv(d.out/'matched_draws.csv',counts)
    write(d.out/'within_call_tests.json',{r["key"]:r for r in results})
    paths=[Path(root)/CFG,Path(__file__),d.prod/'pooled_results.json',d.prod/'sampling_registry.json',
           d.generated/'inputs.json',d.prod/'reported_literature_assignments.csv',
           d.run/'idea_inventory_20261201/cluster_membership.csv',d.run/'idea_inventory_20261201/selected_counts.csv',
           d.p/'biolinkbert/reviews/review_master.json',d.p/'biolinkbert/proposals/proposal_master.json',
           d.p/'biolinkbert/proposals/representations.json']+[d.p/e/'proposals/embeddings.json' for e in (S,B)]
    write(d.out/'manifest.json',dict(config=d.cfg,rows=len(results),sha256={
          str(path.resolve().relative_to(Path(root).resolve())):digest(path) for path in paths},
          local_reviewer_slots=True,unique_applicant_profiles=len(set(d.profile_map().values())),
          persona_outputs=len(d.profile_map()),status='completed'))
    return results

