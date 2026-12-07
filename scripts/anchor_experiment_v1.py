"""Exploratory nearest-teacher-anchor experiment; AN train -> reused dev only."""
from collections import Counter, defaultdict
import json
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from scipy.sparse import hstack

from learnloop.data.model_exports import load_development_data
from learnloop.domain.grading import grade_band_from_scores


def main():
    data, _ = load_development_data(Path('data/manifests/split-v1'),
                                    Path('data/local/evaluation/split-v1'))
    train, dev = data['train'], data['dev']
    texts = [value.text for value, _ in train]
    vectorizers = [TfidfVectorizer(ngram_range=(1, 2), min_df=1),
                   TfidfVectorizer(analyzer='char_wb', ngram_range=(3, 5), min_df=1)]
    train_matrix = hstack([v.fit_transform(texts) for v in vectorizers]).tocsr()
    dev_matrix = hstack([v.transform([value.text for value, _ in dev]) for v in vectorizers]).tocsr()
    by_criterion = defaultdict(lambda: [0, 0])
    exact = 0
    bands = 0
    for i, (value, target) in enumerate(dev):
        similarity = cosine_similarity(dev_matrix[i], train_matrix).ravel()
        scores = {}
        for criterion in target.rubric_scores:
            eligible = [j for j, (anchor, label) in enumerate(train)
                        if anchor.assignment.prompt == value.assignment.prompt
                        and criterion in label.rubric_scores]
            if len(eligible) < 3:
                raise ValueError('Fewer than three train anchors for assignment/criterion')
            nearest = sorted(eligible, key=lambda j: (-similarity[j], j))[:3]
            labels = [train[j][1].rubric_scores[criterion] for j in nearest]
            counts = Counter(labels)
            scores[criterion] = next(label for label in labels if counts[label] == max(counts.values()))
            match = int(scores[criterion] == target.rubric_scores[criterion])
            exact += match
            by_criterion[criterion][0] += match
            by_criterion[criterion][1] += 1
        bands += int(grade_band_from_scores(scores) == target.grade_band)
    report = {'sample': 'AN split-v1 reused dev', 'train_anchors': len(train),
              'dev_works': len(dev), 'criterion_correct': exact,
              'criterion_total': sum(v[1] for v in by_criterion.values()),
              'band_correct': bands, 'band_total': len(dev),
              'by_criterion': dict(sorted(by_criterion.items())),
              'v8_reused_dev_reference': {'criteria': [233, 428], 'bands': [76, 114]},
              'held_out_test_read': False, 'status': 'exploratory_not_for_promotion'}
    out = Path('reports/anchor_experiment_v1')
    out.mkdir(parents=True, exist_ok=True)
    (out / 'results.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
