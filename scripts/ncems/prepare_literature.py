"""Re-encode the fixed PubMed corpus and fit literature-only exploratory regions."""
import argparse,json,sys,time,hashlib,gc
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
import numpy as np
from study_embeddings.factory import create_encoder
from study_embeddings.batched import encode_many
from NOVO.artifacts import atomic_json,digest,file_digest

def main():
 import torch
 from sklearn.cluster import MiniBatchKMeans
 from sklearn.decomposition import PCA
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--analysis',required=True);p.add_argument('--encoder-specs',required=True);a=p.parse_args()
 torch.set_num_threads(4)
 path=ROOT/'data/NCEMS-data/literature/relevant-corpus-from-pubmed.json';source=json.loads(path.read_text());articles=source['articles'];specs=json.loads(Path(a.encoder_specs).read_text())
 assert len({str(r['pmid']) for r in articles})==len(articles)
 texts=['\n\n'.join(str(r.get(k,'')).strip() for k in ('title','abstract') if str(r.get(k,'')).strip()) for r in articles]
 index=[{'pmid':str(r['pmid']),'mesh_terms':r.get('mesh_terms',[]),'publication_date':r.get('publication_date'),'title':r.get('title'),'abstract_available':bool(r.get('abstract'))} for r in articles]
 base=ROOT/'data/NCEMS-data/prepared'/a.analysis/'literature';base.mkdir(parents=True,exist_ok=True);atomic_json(base/'article_index.json',index)
 for key,spec in specs.items():
  encoder=create_encoder({**spec,'batch_size':1});directory=base/key;directory.mkdir(parents=True,exist_ok=True)
  policy={'region_algorithm':'MiniBatchKMeans on complete-content unit vectors','n_clusters':12,'n_init':10,'batch_size':1024,'seed':20261120,'assignment':'nearest_literature_article_region','mesh_assignment':'union_of_10_nearest_literature_articles','interpretation':'exploratory_literature_relative_not_scientific_novelty','region_count_rationale':'Retain the earlier NCEMS preselected 12-cluster resolution; refit all regions from the newly encoded literature alone. No historical centroids or coordinates reused.'}
  identity={'source_file_hash':file_digest(path),'source_articles':len(articles),'date_range':source['date_range'],'encoder':encoder.descriptor(),'pooling_execution':'padded_batched_equivalent_v1','content_tokens':448,'overlap':64,'policy':policy}
  atomic_json(directory/'identity.json',identity)
  chunks=directory/'chunks';chunks.mkdir(exist_ok=True);start=time.time()
  for i in range(0,len(texts),128):
   destination=chunks/f'{i:06d}.npy'
   if not destination.exists():
    values=encode_many(encoder,texts[i:i+128],batch_size=8)
    if any(v['status']!='complete' for v in values):raise ValueError('Empty literature representation')
    np.save(destination,np.asarray([v['vector'] for v in values],dtype=np.float32))
   if i%1024==0:print(json.dumps({'encoder':key,'completed':min(i+128,len(texts)),'total':len(texts),'elapsed_seconds':round(time.time()-start)}),flush=True)
  vectors=np.concatenate([np.load(f) for f in sorted(chunks.glob('*.npy'))]);assert len(vectors)==len(articles)
  np.save(directory/'vectors.npy',vectors)
  cluster=MiniBatchKMeans(n_clusters=12,random_state=20261120,batch_size=1024,n_init=10)
  labels=cluster.fit_predict(vectors);np.save(directory/'regions.npy',labels);np.save(directory/'centers.npy',cluster.cluster_centers_)
  pca=PCA(n_components=2,svd_solver='randomized',random_state=20261120);coordinates=pca.fit_transform(vectors)
  np.save(directory/'coordinates_pca.npy',coordinates);np.save(directory/'pca_components.npy',pca.components_);np.save(directory/'pca_mean.npy',pca.mean_)
  manifest={**identity,'encoder_key':key,'corpus_hash':file_digest(path),'map_hash':digest({'identity':identity,'vectors':file_digest(directory/'vectors.npy'),'regions':file_digest(directory/'regions.npy')}),'n_regions_total':len(set(labels.tolist())),'vector_shape':list(vectors.shape),'region_counts':np.bincount(labels,minlength=12).tolist(),'pca_explained_variance_ratio':pca.explained_variance_ratio_.tolist(),'files':{name:str((directory/name).resolve()) for name in ('vectors.npy','regions.npy','coordinates_pca.npy','pca_components.npy','pca_mean.npy')},'article_index':str((base/'article_index.json').resolve())}
  atomic_json(directory/'manifest.json',manifest);print(json.dumps({'encoder':key,'literature_complete':True,'map_hash':manifest['map_hash']}),flush=True)
  del encoder;gc.collect();torch.mps.empty_cache()
if __name__=='__main__':main()
