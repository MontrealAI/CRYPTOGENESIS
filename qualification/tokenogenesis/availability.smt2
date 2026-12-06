; Scope: nonnegative integer opening funds, liability and disbursement.
; Payments to each service role and actual review costs are already aggregated.
(set-logic QF_LIA)
(declare-const opening Int)
(declare-const reserved Int)
(declare-const paid Int)
(assert (and (>= opening 0) (>= reserved 0) (>= paid 0)))

; A fully funded reservation and bounded payment preclude a negative balance.
(push 1)
(assert (and (<= paid reserved) (<= reserved opening)))
(assert (< (- opening paid) 0))
(check-sat)
(pop 1)

; Uncommitted funds, unused reservation and disbursement conserve opening funds.
(push 1)
(assert (and (<= paid reserved) (<= reserved opening)))
(assert (distinct (+ (- opening reserved) (- reserved paid) paid) opening))
(check-sat)
(pop 1)

; Remove the reserve funding guard and a deficit becomes possible.
(push 1)
(assert (and (<= paid reserved) (< (- opening paid) 0)))
(check-sat)
(pop 1)

; The issue's stipulated example cannot strictly induce service below 142.
(declare-const reward Int)
(push 1)
(assert (and (<= 0 reward) (< reward 142) (> (* 85 reward) 12000)))
(check-sat)
(pop 1)

; At 142 the example is strictly incentivized and fits the stated 600-credit budget.
(push 1)
(assert (and (= reward 142) (> (* 85 reward) 12000) (<= (* 4 reward) 600)))
(check-sat)
(pop 1)
