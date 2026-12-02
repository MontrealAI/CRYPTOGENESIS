typedef long long amount;
amount execute(amount actor, amount op, amount expected, amount observed, amount scale) {
    (void)actor; (void)op;
    return (observed - expected) * scale;
}
amount query(amount actor, amount op, amount expected, amount observed, amount scale) {
    return execute(actor, op, expected, observed, scale);
}
