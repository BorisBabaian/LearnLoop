"""Text-only tree models: fixed structural features and train-fitted latent TF-IDF."""
from dataclasses import dataclass
import re
import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import ExtraTreesClassifier,HistGradientBoostingRegressor
from sklearn.dummy import DummyClassifier
from learnloop.domain.inputs import GradingInput
from learnloop.domain.grading import grade_band_from_scores
from learnloop.models.baseline import LocalPrediction

CANDIDATES=('structure_trees','svd_structure_trees','svd_structure_ordinal')
MARKERS=('потому','поэтому','однако','например','во-первых','во-вторых','следовательно','сравн','данн','процент','риск','провер','гипотез','выборк','вывод','предлага','но','если','возможно','точно','не','because','therefore','however','example','risk','test','evidence','conclusion')


def structural_features(text):
 words=re.findall(r'\b\w+\b',text.lower());n=max(len(words),1);chars=max(len(text),1)
 sentences=[s for s in re.split(r'[.!?]+',text) if s.strip()]
 paragraphs=[s for s in re.split(r'\r?\n\s*\r?\n',text) if s.strip()]
 numbers=re.findall(r'\b\d+(?:[.,]\d+)?',text)
 vals=[len(text),len(words),len(sentences),len(paragraphs),len(set(words))/n,
       sum(map(len,words))/n,len(words)/max(len(sentences),1),len(words)/max(len(paragraphs),1),
       len(numbers),len(set(numbers)),sum(c.isdigit() for c in text)/chars,
       text.count('\n'),sum(bool(re.match(r'\s*(?:[-*•]|\d+[.)])\s',line)) for line in text.splitlines()),
       text.count('«')+text.count('"'),text.count('%'),text.count(':'),text.count(';'),text.count('?'),text.count('!'),text.count('(')]
 lower=text.lower()
 vals.extend(len(re.findall(r'\b'+re.escape(word),lower))/n for word in MARKERS)
 return vals


@dataclass
class TextFeatures:
 latent:bool
 word:object=None
 char:object=None
 svd:object=None

 def fit_transform(self,texts):
  base=np.asarray([structural_features(t) for t in texts],dtype=float)
  if not self.latent:return base
  common=dict(min_df=2,max_features=15000,sublinear_tf=True)
  self.word=TfidfVectorizer(analyzer='word',ngram_range=(1,2),**common)
  self.char=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5),**common)
  x=hstack([self.word.fit_transform(texts),self.char.fit_transform(texts)]).tocsr()
  self.svd=TruncatedSVD(n_components=min(64,x.shape[0]-1,x.shape[1]-1),n_iter=7,random_state=1729)
  return np.hstack([base,self.svd.fit_transform(x)])

 def transform(self,texts):
  base=np.asarray([structural_features(t) for t in texts],dtype=float)
  if not self.latent:return base
  x=hstack([self.word.transform(texts),self.char.transform(texts)]).tocsr()
  return np.hstack([base,self.svd.transform(x)])


@dataclass
class StructuralBaseline:
 features:TextFeatures
 models:dict
 candidate:str
 support:dict

 def predict(self,value):
  if not isinstance(value,GradingInput):raise TypeError('Expected safe GradingInput')
  return self.predict_many([value])[0]

 def predict_many(self,values):
  if any(not isinstance(v,GradingInput) for v in values):raise TypeError('Expected safe GradingInput')
  x=self.features.transform([v.text for v in values]);outputs={k:np.clip(np.rint(m.predict(x)),1,4).astype(int) for k,m in self.models.items()}
  result=[]
  for i,v in enumerate(values):
   required=[c.criterion for c in v.rubric];missing=[c for c in required if c not in outputs];scores={c:int(outputs[c][i]) for c in required if c in outputs}
   result.append(LocalPrediction(status='unsupported_criterion' if missing else 'ok',scores=scores,
     grade_band=None if missing else grade_band_from_scores(scores),unsupported_criteria=missing))
  return result


def fit_structural(rows,candidate):
 if candidate not in CANDIDATES:raise ValueError('Unregistered candidate')
 features=TextFeatures(candidate!='structure_trees');x=features.fit_transform([v.text for v,t in rows]);models={};support={}
 for criterion in sorted({c for v,t in rows for c in t.rubric_scores}):
  indices=[i for i,(v,t) in enumerate(rows) if criterion in t.rubric_scores];y=[rows[i][1].rubric_scores[criterion] for i in indices]
  if len(set(y))==1:model=DummyClassifier(strategy='most_frequent')
  elif candidate.endswith('ordinal'):model=HistGradientBoostingRegressor(max_iter=160,learning_rate=.05,max_leaf_nodes=9,min_samples_leaf=12,l2_regularization=2,early_stopping=False,random_state=1729)
  else:model=ExtraTreesClassifier(n_estimators=240,max_depth=14,min_samples_leaf=3,max_features=.8,n_jobs=1,random_state=1729)
  model.fit(x[indices],y);models[criterion]=model;support[criterion]={'n':len(y),'classes':sorted(set(y)),'single_class_fallback':len(set(y))==1}
 return StructuralBaseline(features,models,candidate,support)
