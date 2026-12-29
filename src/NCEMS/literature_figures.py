"""Literature-fitted PCA displays; no facet is computed in these coordinates."""
import json
from pathlib import Path
import numpy as np


def build(source,finish):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from .summary_figures import MODELS,MODEL_LABELS,G
    from .paths import find_project_root
    metadata=source.get('manifest',{}).get('metadata',{})
    if metadata.get('fixture_only') or not metadata.get('analysis_version') or not metadata.get('run_id'):
        return
    root=find_project_root();base=root/'data/NCEMS-data/prepared'/metadata['analysis_version']
    config_path=root/'results/NCEMS'/metadata['run_id']/metadata['analysis_version']/'analysis_config.json'
    literature=json.loads(config_path.read_text())['settings']['analysis'].get('literature_compatibility',{}) if config_path.exists() else {}
    inputs=[];fig,axes=plt.subplots(2,3,figsize=(13.5,8))
    colors=('#3269a8','#d17b35','#2b8a68')
    for ei,encoder in enumerate(('biolinkbert','specter2')):
        mp=Path(literature.get(encoder,{}).get('manifest_path',base/'literature'/encoder/'manifest.json'))
        pp=base/metadata['run_id']/encoder/'proposals'/'embeddings.json'
        if not mp.exists() or not pp.exists():
            plt.close(fig);return
        manifest=json.loads(mp.read_text());files=manifest['files']
        background=np.load(files['coordinates_pca.npy']);components=np.load(files['pca_components.npy']);mean=np.load(files['pca_mean.npy'])
        rows=[r for r in json.loads(pp.read_text()) if r.get('component')=='whole' and r.get('vector') is not None]
        projected=(np.asarray([r['vector'] for r in rows])-mean)@components.T
        allxy=np.vstack((background,projected));xmin,ymin=allxy.min(0);xmax,ymax=allxy.max(0)
        dx=(xmax-xmin)*.04;dy=(ymax-ymin)*.04
        inputs.append({'encoder':encoder,'map_hash':manifest['map_hash'],'sources':[r['sample_uid'] for r in rows],'coordinates':projected.tolist()})
        for ci,condition in enumerate(G):
            ax=axes[ei,ci]
            ax.scatter(background[:,0],background[:,1],s=2,alpha=.025,color='#555555',rasterized=True)
            human=[i for i,r in enumerate(rows) if r['origin']=='human']
            ax.scatter(projected[human,0],projected[human,1],s=40,color='#bc3f46',edgecolors='white',lw=.5,zorder=4)
            for model,color in zip(MODELS,colors):
                indices=[i for i,r in enumerate(rows) if r.get('model')==model and r.get('condition')==condition]
                ax.scatter(projected[indices,0],projected[indices,1],s=32,color=color,alpha=.85,marker='^',edgecolors='white',lw=.4,zorder=3)
            ax.set_xlim(xmin-dx,xmax+dx);ax.set_ylim(ymin-dy,ymax+dy)
            ax.set_title(('Independent','Sequential','Persona')[ci]+' · '+('BioLinkBERT' if ei==0 else 'SPECTER2'))
            variance=manifest['pca_explained_variance_ratio']
            ax.set_xlabel(f'Literature PC1 ({variance[0]:.1%})');ax.set_ylabel(f'Literature PC2 ({variance[1]:.1%})')
            ax.spines[['top','right']].set_visible(False)
    handles=[Line2D([],[],marker='o',ls='',color='#bc3f46',label='Human (n=23)')]+[Line2D([],[],marker='^',ls='',color=c,label=l) for c,l in zip(colors,MODEL_LABELS)]
    fig.legend(handles=handles,loc='upper center',bbox_to_anchor=(.5,1.03),ncol=4,frameon=False)
    finish(fig,'literature_proposal_projection','Gray: fixed 39,538-article literature reference. Whole-proposal scientific abstracts projected onto literature-only PCA.\nAxes are encoder-specific; 2D overlap is not equivalence or a diversity test. Incomplete generated cells remain incomplete.','supported',inputs)
