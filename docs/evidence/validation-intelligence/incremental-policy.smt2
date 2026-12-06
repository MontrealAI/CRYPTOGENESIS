; Bounded acceptance model. Cryptographic outcomes are abstract Boolean inputs.
(set-logic QF_LIA)
(declare-const policy-matches Bool)
(declare-const anchor-matches Bool)
(declare-const witness-signatures-valid Bool)
(declare-const issued Int)
(declare-const expiry Int)
(declare-const checked-at Int)
(declare-const base-height Int)
(declare-const next-height Int)
(declare-const final-height Int)
(declare-const first-seal-valid Bool)
(declare-const second-seal-valid Bool)
(declare-const first-root-matches Bool)
(declare-const second-root-matches Bool)
(declare-const worker-receipt-matches Bool)
(declare-const durable-pending Bool)

(define-fun admitted-base () Bool
  (and policy-matches anchor-matches witness-signatures-valid
       (<= issued checked-at) (< checked-at expiry)))
(define-fun accepted-first () Bool
  (and admitted-base (= next-height (+ base-height 1)) first-seal-valid first-root-matches))
(define-fun accepted-final () Bool
  (and accepted-first (= final-height (+ next-height 1)) second-seal-valid second-root-matches))
(define-fun can-commit () Bool
  (and worker-receipt-matches durable-pending))

; The incremental rule can accept valid history, and a checked queue result can commit.
(push)
(assert accepted-final)
(assert can-commit)
(check-sat)
(pop)
; An expired witness cannot authorize a successor.
(push)
(assert (>= checked-at expiry))
(assert accepted-final)
(check-sat)
(pop)
; A replaced policy or exact anchor cannot authorize a cached successor.
(push)
(assert (not (and policy-matches anchor-matches)))
(assert accepted-final)
(check-sat)
(pop)
; A rollback or skipped height cannot satisfy the successor rule.
(push)
(assert (not (= next-height (+ base-height 1))))
(assert accepted-first)
(check-sat)
(pop)
; Interruption leaves an authenticated earlier observation available.
(push)
(assert accepted-first)
(assert (not second-seal-valid))
(assert (not accepted-final))
(check-sat)
(pop)
; A missing earlier certificate prevents acceptance later.
(push)
(assert (not first-seal-valid))
(assert accepted-final)
(check-sat)
(pop)
; Independent checking and durable admission remain necessary.
(push)
(assert (not (and worker-receipt-matches durable-pending)))
(assert can-commit)
(check-sat)
(pop)
