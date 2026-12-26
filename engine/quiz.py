"""Adaptive quiz: ask the question that is expected to remove the most uncertainty."""
from .content import Q_BY_TOPIC, QUESTIONS
from .knowledge import entropy, p_correct, posterior

LENGTH = {"semester": 12, "skill": 12, "gate": 18}
MIN_QUESTIONS = 6
STOP_GAIN = 0.004


def information_gain(p, difficulty):
    right = p_correct(p, difficulty)
    after = right * entropy(posterior(p, True, difficulty)) + (1 - right) * entropy(posterior(p, False, difficulty))
    return max(0.0, entropy(p) - after)


def next_question(state, weights, asked, limit):
    """Return (question id, expected gain) or (None, 0) when the quiz should stop."""
    if len(asked) >= limit:
        return None, 0.0
    per_topic = {}
    for qid in asked:
        per_topic[QUESTIONS[qid]["topic"]] = per_topic.get(QUESTIONS[qid]["topic"], 0) + 1
    top = max(weights.values(), default=1)
    best, best_score = None, 0.0
    for tid, w in weights.items():
        for qid in Q_BY_TOPIC.get(tid, []):
            if qid in asked:
                continue
            gain = information_gain(state[tid], QUESTIONS[qid]["difficulty"])
            # important topics first; spread over topics before repeating one
            score = gain * (0.4 + 0.6 * w / top) / (1 + 1.5 * per_topic.get(tid, 0))
            if score > best_score:
                best, best_score = qid, score
    if best is None or (len(asked) >= MIN_QUESTIONS and best_score < STOP_GAIN):
        return None, 0.0
    return best, best_score
