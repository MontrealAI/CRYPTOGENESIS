; Run with z3 conservation.smt2. Expected sequence: unsat, sat, unsat, unsat, sat, unsat, sat.
; Arithmetic refinement only. Identity, signatures, transitions and wallets are replayed separately.
(set-logic QF_LIA)
; a = liquid account holdings excluding treasury and reserve, t = treasury, r = reserve,
; x = Wasm/EVM/Jobs locked principal, c = active unpaid reserve commitments, p = reserve payments.
(declare-const a Int) (declare-const t Int) (declare-const r Int)
(declare-const x Int) (declare-const c Int) (declare-const p Int)
(declare-const A Int) (declare-const T Int) (declare-const R Int)
(declare-const X Int) (declare-const C Int) (declare-const P Int)
(declare-const cap Int) (declare-const initialReserve Int)
(declare-const q Int) (declare-const f Int) (declare-const v Int) (declare-const expire Int)
; f is total charged fees and v its validator share. Unit movements below are net bucket changes.
(define-fun inv ((la Int) (tr Int) (fr Int) (locked Int) (comm Int) (paid Int)) Bool
  (and (>= la 0) (>= tr 0) (>= fr 0) (>= locked 0) (>= paid 0) (>= comm 0) (<= comm fr)
       (= (+ la tr fr locked) cap) (= (+ fr paid) initialReserve)))
(define-fun move ((da Int) (dt Int) (dr Int) (dx Int) (dc Int) (dp Int)) Bool
  (and (= A (+ a da)) (= T (+ t dt)) (= R (+ r dr)) (= X (+ x dx))
       (= C (+ c dc (- expire))) (= P (+ p dp))))
; Induction base from an integer genesis allocation and unspent, uncommitted reserve.
(push)
(assert (and (>= a 0) (>= t 0) (>= r 0) (= x 0) (= p 0) (= c 0)
             (= (+ a t r) cap) (= r initialReserve) (not (inv a t r x c p))))
(check-sat)
(pop)
(assert (inv a t r x c p))
(assert (and (> q 0) (>= f 0) (>= v 0) (<= v f) (>= expire 0) (<= expire c)))
; Treasury top-ups use normal transfer incoming to treasury. Transfers/fees to ordinary
; fee collectors are internal to a; infrastructure-only changes have zero aggregate movement.
(define-fun transition () Bool
  (or (move 0 0 0 0 0 0)
      (and (>= a f) (move (- v f) (- f v) 0 0 0 0))
      (and (>= a (+ q f)) (move (- v (+ q f)) (+ q (- f v)) 0 0 0 0))
      (and (>= t q) (move q (- q) 0 0 0 0))
      (and (<= (+ c q) r) (move 0 0 0 0 q 0))
      (and (<= (+ q expire) c) (move q 0 (- q) 0 (- q) q))
      (and (>= a (+ q f)) (move (- v (+ q f)) (- f v) 0 q 0 0))
      (and (>= x q) (>= a f) (move (+ q (- v f)) (- f v) 0 (- q) 0 0))))
; Nonvacuity: a positive award transition can execute.
(push)
(assert (and transition (> P p)))
(check-sat)
(pop)
; Unbounded induction step for a selected chain whose genesis satisfies inv with paid=comm=locked=0.
(push)
(assert (and transition (not (inv A T R X C P))))
(check-sat)
(pop)
; An awarded unit cannot be issued an extra time through a move that satisfies the transition.
(push)
(assert (and transition (> (+ A T R X) cap)))
(check-sat)
(pop)
; Deliberately broken issuance rule is detected.
(push)
(assert (and (move q 0 0 0 0 0) (not (inv A T R X C P))))
(check-sat)
(pop)
; One-shot reward authorization with a persistent uniqueness bit for each job and artifact.
(declare-const jobUsed Bool) (declare-const artifactUsed Bool)
(declare-const JobUsed Bool) (declare-const ArtifactUsed Bool)
(declare-const futureJobUsed Bool) (declare-const futureArtifactUsed Bool)
(define-fun award ((oldJob Bool) (oldArtifact Bool) (newJob Bool) (newArtifact Bool)) Bool
  (and (not oldJob) (not oldArtifact) newJob newArtifact))
; Once accepted, the same job and the same artifact cannot be accepted again; the
; per-identity bits persist across intervening steps. This abstracts digest equality.
(push)
(assert (and (award jobUsed artifactUsed JobUsed ArtifactUsed)
             (or (award JobUsed false futureJobUsed futureArtifactUsed)
                 (award false ArtifactUsed futureJobUsed futureArtifactUsed))))
(check-sat)
(pop)
; A model lacking the artifact prior-use guard admits paying an already used artifact for a fresh job.
(push)
(assert (and (not jobUsed) artifactUsed JobUsed ArtifactUsed))
(check-sat)
(pop)
