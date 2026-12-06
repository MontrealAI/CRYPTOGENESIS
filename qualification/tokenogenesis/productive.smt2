; Independent arithmetic checks for the registered shared construction.
(set-logic QF_LRA)
(declare-const route Real)
(define-fun positive () Bool (> (- (* (/ 4.0 5.0) 4.0 (- 225000.0 route)) 600000.0) 0.0))
(assert (>= route 0.0))
(push)
(assert (not (= positive (< route 37500.0))))
(check-sat)
(pop)

; Batch disbursement must precede all receipts. Deposits are restricted.
(declare-const deposit Real)
(assert (and (>= deposit 0.0) (<= deposit 300000.0)))
(push)
(assert (>= (- 700000.0 600000.0 (* 4.0 75000.0)) 0.0))
(check-sat)
(pop)

; Earned staged invoices reduce the binding cash prefix to the first delivery.
(push)
(assert (and (>= (- 700000.0 600000.0 75000.0) 0.0)
             (>= (- (+ 700000.0 300000.0) 600000.0 (* 2.0 75000.0)) 0.0)
             (>= (- (+ 700000.0 600000.0) 600000.0 (* 3.0 75000.0)) 0.0)
             (>= (- (+ 700000.0 900000.0) 600000.0 (* 4.0 75000.0)) 0.0)))
(check-sat)
(pop)

; Even a full customer deposit per buyer cannot fill an earlier cash gap.
(push)
(assert (>= (- (+ 670000.0 (* 4.0 deposit)) (* 4.0 deposit) 600000.0 75000.0) 0.0))
(check-sat)
(pop)

; The high-cost second stage cannot draw only on earned surplus.
(push)
(assert (>= (- 300000.0 300000.0 (* 2.0 75000.0)) 0.0))
(check-sat)
(pop)
