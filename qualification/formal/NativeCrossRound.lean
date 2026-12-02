import SameParentQuorum

/- Safety spec for a *single* authenticated certified-parent context. Votes in
   a durable journal are stored newest first. A repeated delivery of the same
   vote references its existing entry. Faulty seats have unrestricted journals. -/
namespace Evolution

inductive Phase where
  | prevote | precommit
  deriving DecidableEq, Repr

structure Vote (V : Type) where
  round : Nat
  phase : Phase
  value : V
  deriving DecidableEq, Repr

def Vote.slot (v : Vote V) : Nat :=
  2 * v.round + (if v.phase = .precommit then 1 else 0)

def lastLock : List (Vote V) → Option (Vote V)
  | [] => none
  | v :: vs => if v.phase = .precommit then some v else lastLock vs

def permits (proof : Nat → V → Prop) (prior : List (Vote V)) (v : Vote V) : Prop :=
  match v.phase with
  | .precommit => proof v.round v.value
  | .prevote =>
    match lastLock prior with
    | none => True
    | some l => v.value = l.value ∨ ∃ t, l.round ≤ t ∧ t < v.round ∧ proof t v.value

inductive Valid (proof : Nat → V → Prop) : List (Vote V) → Prop where
  | empty : Valid proof []
  | add {prior v} : Valid proof prior → (∀ u ∈ prior, u.slot < v.slot) →
      permits proof prior v → Valid proof (v :: prior)

private theorem equal_of_same_slot {proof : Nat → V → Prop} {vs : List (Vote V)}
    (h : Valid proof vs) {a b : Vote V} (ha : a ∈ vs) (hb : b ∈ vs)
    (slots : a.slot = b.slot) : a = b := by
  induction h with
  | empty => simp at ha
  | @add prior v _ ordered _ ih =>
    rcases List.mem_cons.mp ha with av | ma
    · rcases List.mem_cons.mp hb with bv | mb
      · exact av.trans bv.symm
      · subst a
        have := ordered b mb
        omega
    · rcases List.mem_cons.mp hb with bv | mb
      · subst b
        have := ordered a ma
        omega
      · exact ih ma mb

private theorem precommit_needs_proof {P : Nat → V → Prop} {vs : List (Vote V)}
    (h : Valid P vs) {v : Vote V} (mem : v ∈ vs) (phase : v.phase = .precommit) :
    P v.round v.value := by
  induction h with
  | empty => simp at mem
  | add _ _ permitted ih =>
    rcases List.mem_cons.mp mem with rfl | tail
    · simpa [permits, phase] using permitted
    · exact ih tail

private theorem retained_lock {P : Nat → V → Prop} {vs : List (Vote V)}
    (h : Valid P vs) {c : Vote V} (seen : c ∈ vs) (commit : c.phase = .precommit) :
    ∃ l, lastLock vs = some l ∧ l ∈ vs ∧ l.phase = .precommit ∧ c.round ≤ l.round := by
  induction h with
  | empty => simp at seen
  | @add prior v _ newer _ ih =>
    by_cases hv : v.phase = .precommit
    · refine ⟨v, by simp [lastLock, hv], by simp, hv, ?_⟩
      rcases List.mem_cons.mp seen with rfl | hc
      · exact Nat.le_refl _
      · have lt := newer c hc
        simp [Vote.slot, commit, hv] at lt
        omega
    · rcases List.mem_cons.mp seen with rfl | hc
      · contradiction
      · obtain ⟨l, locked, mem, phase, lower⟩ := ih hc
        exact ⟨l, by simp [lastLock, hv, locked], List.mem_cons_of_mem _ mem, phase, lower⟩

/-- A signer that precommitted at r cannot supply the first divergent later
    prevote quorum. Even an intervening precommit carries its own prevote proof. -/
theorem journal_barrier {P : Nat → V → Prop} {vs : List (Vote V)}
    (h : Valid P vs) {r s : Nat} {v w : V}
    (commit : ⟨r, .precommit, v⟩ ∈ vs) (vote : ⟨s, .prevote, w⟩ ∈ vs)
    (later : r < s) (earlier : ∀ t u, r ≤ t → t < s → P t u → u = v) : w = v := by
  induction h with
  | empty => simp at commit
  | @add prior x legal newer allowed ih =>
    rcases List.mem_cons.mp vote with eq | hv
    · subst x
      obtain hc := List.mem_cons.mp commit
      simp at hc
      obtain ⟨l, lock, mem, phase, low⟩ := retained_lock legal hc rfl
      change r ≤ l.round at low
      have upper := newer l mem
      simp [Vote.slot, phase] at upper
      have lv := earlier l.round l.value low (by omega) (precommit_needs_proof legal mem phase)
      simp [permits, lock] at allowed
      rcases allowed with same | ⟨t, lt, ts, cert⟩
      · exact same.trans lv
      · exact earlier t w (by omega) ts cert
    · rcases List.mem_cons.mp commit with eq | hc
      · subst x
        have := newer _ hv
        simp [Vote.slot] at this
        omega
      · exact ih hc hv

/-- A common healthy seat, derived from the SAME union budget for every phase,
    round and candidate signing route at this certified parent. -/
private theorem honest_intersection {n q f : Nat} (L R F : Nat → Bool)
    (left : q ≤ Emergence.tally n L) (right : q ≤ Emergence.tally n R)
    (budget : Emergence.tally n F ≤ f) (margin : n + f < 2*q) :
    ∃ i, i < n ∧ L i = true ∧ R i = true ∧ F i = false := by
  classical
  apply Classical.byContradiction
  intro missing
  let common := fun i => L i && R i
  have bounded (k : Nat) (hk : k ≤ n) :
      Emergence.tally k common ≤ Emergence.tally k F := by
    induction k with
    | zero => simp [Emergence.tally]
    | succ k ih =>
      have smaller := ih (by omega)
      have casesAt : common k = true → F k = true := by
        intro yes
        have both := Bool.and_eq_true_iff.mp yes
        cases hf : F k with
        | true => rfl
        | false => exact False.elim (missing ⟨k, by omega, both.1, both.2, hf⟩)
      cases hc : common k
      · simp [Emergence.tally, hc]; omega
      · have hf := casesAt hc
        simp [Emergence.tally, hc, hf]; omega
  have cap := bounded n (by omega)
  have overlap := Emergence.overlap_lower_bound L R left right
  change Emergence.tally n (fun i => L i && R i) ≤ Emergence.tally n F at cap
  omega

structure Context (V : Type) where
  n : Nat
  q : Nat
  f : Nat
  faulty : Nat → Bool
  journal : Nat → List (Vote V)

def signers [DecidableEq V] (c : Context V) (v : Vote V) (i : Nat) : Bool :=
  decide (v ∈ c.journal i)

def qc [DecidableEq V] (c : Context V) (p : Phase) (r : Nat) (v : V) : Prop :=
  c.q ≤ Emergence.tally c.n (signers c ⟨r, p, v⟩)

structure Assumptions [DecidableEq V] (c : Context V) : Prop where
  budget : Emergence.tally c.n c.faulty ≤ c.f
  margin : c.n + c.f < 2*c.q
  durable : ∀ i, i < c.n → c.faulty i = false → Valid (qc c .prevote) (c.journal i)

private theorem intersecting_votes [DecidableEq V] {c : Context V} (h : Assumptions c)
    {p₁ p₂ : Phase} {r s : Nat} {v w : V} (a : qc c p₁ r v) (b : qc c p₂ s w) :
    ∃ i, Valid (qc c .prevote) (c.journal i) ∧ ⟨r, p₁, v⟩ ∈ c.journal i ∧ ⟨s, p₂, w⟩ ∈ c.journal i := by
  obtain ⟨i, below, first, second, honest⟩ :=
    honest_intersection _ _ _ a b h.budget h.margin
  exact ⟨i, h.durable i below honest, by simpa [signers] using first, by simpa [signers] using second⟩

private theorem same_round [DecidableEq V] {c : Context V} (h : Assumptions c)
    {r : Nat} {v w : V} (a : qc c .prevote r v) (b : qc c .prevote r w) : v = w := by
  obtain ⟨_, valid, ma, mb⟩ := intersecting_votes h a b
  have eq := equal_of_same_slot valid ma mb rfl
  exact congrArg Vote.value eq

/-- Every later prevote quorum has the certified value. Rounds and values are
    unbounded; no delivery, timeout, leader fairness or timing premise is used. -/
theorem later_prevote [DecidableEq V] {c : Context V} (h : Assumptions c) {r : Nat} {v : V}
    (prev : qc c .prevote r v) (commit : qc c .precommit r v)
    (s : Nat) (after : r ≤ s) (w : V) (next : qc c .prevote s w) : w = v := by
  induction s using Nat.strongRecOn generalizing w with
  | ind s ih =>
    by_cases same : r = s
    · subst s
      exact same_round h next prev
    · obtain ⟨_, valid, a, b⟩ := intersecting_votes h commit next
      exact journal_barrier valid a b (by omega) (fun t u rt ts cert => ih t ts rt u cert)

/-- Native round safety at a common parent, including mixed candidate routes. -/
theorem cross_round_agreement [DecidableEq V] {c : Context V} (h : Assumptions c)
    {r s : Nat} {v w : V}
    (pv : qc c .prevote r v) (pc : qc c .precommit r v)
    (qv : qc c .prevote s w) (qc' : qc c .precommit s w) : v = w := by
  by_cases order : r ≤ s
  · exact (later_prevote h pv pc s order w qv).symm
  · exact later_prevote h qv qc' r (by omega) v pv

/-- A peer may latch finality on the precommit quorum before assembling the
    public seal. An honest precommitter necessarily saw same-round prevotes. -/
theorem precommit_implies_prevote [DecidableEq V] {c : Context V} (h : Assumptions c)
    {r : Nat} {v : V} (commit : qc c .precommit r v) : qc c .prevote r v := by
  obtain ⟨_, valid, mem, _⟩ := intersecting_votes h commit commit
  exact precommit_needs_proof valid mem rfl

theorem precommit_agreement [DecidableEq V] {c : Context V} (h : Assumptions c)
    {r s : Nat} {v w : V} (pc : qc c .precommit r v) (pc' : qc c .precommit s w) : v = w :=
  cross_round_agreement h (precommit_implies_prevote h pc) pc (precommit_implies_prevote h pc') pc'

/-- A certified path can change every subsequent roster and phase route. Only
    the same authenticated predecessor determines the next context and state. -/
inductive Path {S V : Type} [DecidableEq V] (ctx : S → Context V) (advance : S → V → S) :
    S → List V → Prop where
  | stop (s) : Path ctx advance s []
  | step {s v tail r} : qc (ctx s) .prevote r v → qc (ctx s) .precommit r v →
      Path ctx advance (advance s v) tail → Path ctx advance s (v :: tail)

/-- Histories from common trusted state agree up to the shorter height. Each
    authenticated predecessor may use its own validator set and fault bound. -/
theorem certified_prefix [DecidableEq V] {ctx : S → Context V} {advance : S → V → S}
    (sound : ∀ s, Assumptions (ctx s)) {s : S} {xs ys : List V}
    (x : Path ctx advance s xs) (y : Path ctx advance s ys) :
    xs <+: ys ∨ ys <+: xs := by
  induction x generalizing ys with
  | stop => exact Or.inl (List.nil_prefix)
  | @step s v tail r pv pc rest ih =>
    cases y with
    | stop => exact Or.inr (List.nil_prefix)
    | @step _ w suffix t qv qc' other =>
      have same := cross_round_agreement (sound s) pv pc qv qc'
      subst w
      rcases ih other with forward | backward
      · obtain ⟨suffix, append⟩ := forward
        exact Or.inl ⟨suffix, congrArg (List.cons v) append⟩
      · obtain ⟨suffix, append⟩ := backward
        exact Or.inr ⟨suffix, congrArg (List.cons v) append⟩

#print axioms journal_barrier
#print axioms cross_round_agreement
#print axioms precommit_agreement
#print axioms certified_prefix

end Evolution
