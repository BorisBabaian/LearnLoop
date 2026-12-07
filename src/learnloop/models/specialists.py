"""Select criterion heads using training CV reports, never a query target."""
from fractions import Fraction
from learnloop.models.baseline import LocalBaseline


def select_heads(metrics):
    order = list(metrics)
    required = set().union(*(m['criteria'] for m in metrics.values()))
    choices = {}
    for criterion in sorted(required):
        eligible = [name for name in order if criterion in metrics[name]['criteria']]
        opportunities = {metrics[name]['criteria'][criterion]['opportunities'] for name in eligible}
        if len(opportunities) != 1 or 0 in opportunities:
            raise ValueError('Criterion CV denominators must match and be positive')
        def rank(name):
            c = metrics[name]['criteria'][criterion]
            return (-Fraction(c['matches'], c['opportunities']),
                    c['mae_valid'] if c['mae_valid'] is not None else float('inf'), order.index(name))
        choices[criterion] = min(eligible, key=rank)
    return choices


def combine_heads(components, choices):
    models, support = {}, {}
    for criterion, name in choices.items():
        source = components[name]
        if criterion not in source.models:
            raise ValueError('Selected criterion has no trained head')
        models[criterion] = source.models[criterion]
        support[criterion] = source.support[criterion] | {'selected_component': name}
    return LocalBaseline(models, support, 'criterion-specialists-v8', 'text_criterion_specialists_v8')
