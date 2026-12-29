def fuse(*rankings):
    scores = {}
    rows = {}
    for ranking in rankings:
        seen = set()
        for rank, row in enumerate(ranking[:20], 1):
            key = row["id"]
            if key in seen:
                continue
            seen.add(key)
            rows[key] = row
            scores[key] = scores.get(key, 0) + 1 / (60 + rank)
    return [
        {**rows[key], "score": score}
        for key, score in sorted(scores.items(), key=lambda pair: -pair[1])
    ]


def rerank(query, ranking, network):
    candidates = [
        {
            **row,
            "rrf": row["score"],
            "score": network.score(query, row["heading"] + " " + row["text"]),
        }
        for row in ranking[:10]
    ]
    return sorted(candidates, key=lambda row: -row["score"])
