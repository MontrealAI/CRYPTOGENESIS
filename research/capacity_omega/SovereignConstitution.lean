import Lean.Elab.Tactic.Omega

/-!
SOVEREIGN Ω: bounded formal model of consensus, R3.18 restoration and C1.
Source targets: main 773b254d5b6702645566a241e036ad6ef5d23d1b,
cryptogenesis/ledger.py quorum/_quorum;
research/operational_sovereignty/engine/reviewers.py counts/selection (R3.18
§§8.1,9.11,9.17; exact review SHA256
45ea0d04b54b3d5b508b0ac07260f0b73d0cc93fd9afdf2530a89aad5738810d);
research/financial_genesis_potential/convergence/history05/monetary.py
C, PURPOSE, invariant, retirement_stress, validate_terms, transition.
C1 is proposed, TEST-only. Abstract models do not establish legal adoption,
signatures, durable locks, distinct physical entities, cross-roster safety,
Python/native refinement, issuance authorization or actual burn activation.
-/
namespace SovereignConstitution

structure Vote where
  a : Bool
  b : Bool
  byzantine : Bool

/-- One row per distinct authorized predecessor seat. Duplicate/unknown
    key rejection and authenticated signatures are external preconditions. -/
def num (p : Vote → Bool) : List Vote → Nat
  | [] => 0
  | v :: vs => (if p v then 1 else 0) + num p vs

def both (v : Vote) : Bool := v.a && v.b

theorem intersection_lower (vs : List Vote) :
    num Vote.a vs + num Vote.b vs ≤ vs.length + num both vs := by
  induction vs with
  | nil => simp [num]
  | cons v vs ih =>
    cases ha : v.a <;> cases hb : v.b <;> simp [num, both, ha, hb] <;> omega

/-- Honest lock hypothesis: at the same consensus decision coordinate,
    an honest signer does not authorize both conflicting final values.
    For cross-view safety this requires the actual locking/justification
    protocol, not merely a per-round anti-double-signing check. -/
def Locked (vs : List Vote) : Prop :=
  ∀ v, v ∈ vs → both v = true → v.byzantine = true

theorem intersection_byzantine_bound (vs : List Vote)
    (h : Locked vs) : num both vs ≤ num Vote.byzantine vs := by
  induction vs with
  | nil => simp [num]
  | cons v vs ih =>
    have ht : Locked vs := by
      intro w hw
      exact h w (by simp [hw])
    have htail := ih ht
    have hv := h v (by simp)
    cases hb : both v with
    | false => cases hz : v.byzantine <;> simp [num, hb, hz] <;> omega
    | true =>
      have hz := hv hb
      simp [num, hb, hz]
      omega

theorem no_conflicting_quorums (vs : List Vote) (q f : Nat)
    (locked : Locked vs) (bounded : num Vote.byzantine vs ≤ f)
    (overlap : vs.length + f < q+q) :
    ¬ (q ≤ num Vote.a vs ∧ q ≤ num Vote.b vs) := by
  have lower := intersection_lower vs
  have upper := intersection_byzantine_bound vs locked
  omega

theorem four_seat_safety (vs : List Vote) (n : vs.length = 4)
    (locked : Locked vs) (bounded : num Vote.byzantine vs ≤ 1) :
    ¬ (3 ≤ num Vote.a vs ∧ 3 ≤ num Vote.b vs) := by
  exact no_conflicting_quorums vs 3 1 locked bounded (by omega)

theorem seven_seat_safety (vs : List Vote) (n : vs.length = 7)
    (locked : Locked vs) (bounded : num Vote.byzantine vs ≤ 2) :
    ¬ (5 ≤ num Vote.a vs ∧ 5 ≤ num Vote.b vs) := by
  exact no_conflicting_quorums vs 5 2 locked bounded (by omega)

theorem vote_count_within_roster (vs : List Vote) (p : Vote → Bool) :
    num p vs ≤ vs.length := by
  induction vs with
  | nil => simp [num]
  | cons v vs ih => cases h : p v <;> simp [num, h] <;> omega

/-- Seven predecessor seats, three permanently lost, all other seats vote.
    Recovery cannot fabricate the fifth old-roster vote or use a new
    committee as the outgoing certificate. Separately authorized repair
    and an admitted new roster are distinct operations. -/
theorem no_fifth_old_vote (survivors : List Vote) (n : survivors.length ≤ 4) :
    num Vote.a survivors < 5 := by
  have h := vote_count_within_roster survivors Vote.a
  omega

def structural (full permanent : Nat) : Nat := full - permanent
def repair (full threshold permanent : Nat) : Nat :=
  threshold - structural full permanent
def available (full permanent excluded : Nat) : Nat :=
  structural full permanent - excluded

theorem repair_is_minimum (full threshold permanent : Nat)
    (p : permanent ≤ full) (q : threshold ≤ full) :
    structural full permanent + repair full threshold permanent ≥ threshold ∧
    repair full threshold permanent ≤ permanent := by
  simp only [repair, structural]
  omega

theorem no_extra_exceptional_appointments (full threshold permanent appointments : Nat)
    (h : appointments = repair full threshold permanent) (q : threshold ≤ full)
    (p : permanent ≤ full) : appointments ≤ permanent := by
  have hm := (repair_is_minimum full threshold permanent p q).2
  omega

theorem no_repair_from_temporary_absence (full threshold permanent _excluded : Nat)
    (stable : threshold ≤ structural full permanent) :
    repair full threshold permanent = 0 := by
  unfold repair
  omega

/-- Repair depends only on qualifying permanent vacancies remaining after
    lawful alternate exhaustion; exclusions affect available voters. -/
def counts (full threshold permanent excluded : Nat) : Nat × Nat × Nat :=
  (structural full permanent, repair full threshold permanent, available full permanent excluded)

theorem minimum_does_not_depend_on_exclusion (full threshold permanent x y : Nat) :
    (counts full threshold permanent x).2.1 = (counts full threshold permanent y).2.1 := rfl

theorem repaired_but_still_no_decision
    (full threshold permanent excluded votes : Nat)
    (p : permanent ≤ full) (_q : threshold ≤ full)
    (loss : structural full permanent < threshold)
    (ex : 0 < excluded) (eh : excluded ≤ structural full permanent)
    (v : votes ≤ available full permanent excluded + repair full threshold permanent) :
    votes < threshold := by
  unfold available repair structural at *
  omega

theorem no_decision_without_fresh_votes (threshold eligible affirmative : Nat)
    (h : affirmative ≤ eligible) (few : eligible < threshold) :
    affirmative < threshold := by omega

theorem r318_example : repair 4 3 2 = 1 ∧ available 4 2 1 + repair 4 3 2 = 2 := by decide

/-- Exact C1 modeled atom denominations (9 decimals). -/
def atom : Nat := 10^9
def ceiling : Nat := 10^18
def founder : Nat := 52200000 * atom
inductive Bucket where
  | frontier | security | ecosystem | treasury | personal
  deriving DecidableEq, Repr

def cap : Bucket → Nat
  | .frontier => 500000000 * atom
  | .security => 200000000 * atom
  | .ecosystem => 150000000 * atom
  | .treasury => 97800000 * atom
  | .personal => founder

theorem allocation_exact :
    cap .frontier + cap .security + cap .ecosystem + cap .treasury + cap .personal = ceiling := by decide

theorem founder_exact : founder = 52200000000000000 := by decide

inductive Purpose where
  | incrementalNetDelivery | deliveredService | qualifiedAdoption | continuityDelivered
  deriving DecidableEq, Repr

def purpose : Bucket → Option Purpose
  | .frontier => some .incrementalNetDelivery
  | .security => some .deliveredService
  | .ecosystem => some .qualifiedAdoption
  | .treasury => some .continuityDelivered
  | .personal => none

def PurposeValid (b : Bucket) (p : Purpose) : Prop := purpose b = some p

theorem personal_not_institutional_issuance (p : Purpose) : ¬ PurposeValid .personal p := by
  intro h
  simp [PurposeValid, purpose] at h

theorem security_purpose_only (p : Purpose) (h : PurposeValid .security p) :
    p = .deliveredService := by
  unfold PurposeValid purpose at h
  exact Option.some.inj h.symm

/-- C1's all-in exposure test is separate from net allocation debit. -/
theorem purpose_budget_no_overspend (b : Bucket) (existing gross fee : Nat)
    (h : existing+gross+fee ≤ cap b) : existing+gross ≤ cap b ∧ fee ≤ cap b := by omega

theorem allocation_preservation (b : Bucket) (free debited earned committed : Nat)
    (h : cap b = free+debited+earned+committed) (net : Nat) (n : net ≤ earned) :
    cap b = free + (debited+net) + (earned-net) + committed := by omega

/-- C1 retirement_stress is only an arithmetic stress lemma. It admits
    no live burn or issuance. Lifetime issuance, not circulating supply,
    consumes headroom; retiring units never recreates issuance capacity. -/
def outstanding (issued retired : Nat) := issued-retired
def unissued (issued limit : Nat) := limit-issued

theorem retirement_issuance_conservation
    (issued retired burn mint limit : Nat)
    (h1 : retired+burn ≤ issued) (h2 : issued+mint ≤ limit) :
    outstanding (issued+mint) (retired+burn) + (retired+burn) +
      unissued (issued+mint) limit = limit := by
  unfold outstanding unissued
  omega

theorem burn_never_reopens (issued retired burn limit : Nat)
    (h1 : retired+burn ≤ issued) (h2 : issued ≤ limit) (mint : Nat)
    (h3 : mint ≤ unissued issued limit) :
    outstanding issued (retired+burn) + mint ≤ limit ∧
    unissued issued limit = limit-issued := by
  unfold unissued outstanding at *
  omega

theorem full_lifetime_ceiling_no_reissue (mint : Nat)
    (h : mint ≤ unissued ceiling ceiling) : mint = 0 := by
  unfold unissued at h
  omega

theorem paid_net_from_existing_money_first (gross matched : Nat)
    (h : matched ≤ gross) : matched + (gross-matched) = gross := by omega

inductive Stage where
  | committed | delivered | earned | paid | cancelled
  deriving DecidableEq, Repr

/-- Source transition rejects terminal paid/cancelled and demands earned,
    valid instruction, sufficient authority and no unresolved holds.
    These are assumptions supplied by authenticators, not proven here. -/
def MaySettle (stage : Stage) (instruction authority clear : Prop) : Prop :=
  stage = .earned ∧ instruction ∧ authority ∧ clear

def afterSettlement (_ : Stage) : Stage := .paid

theorem earned_is_necessary (stage : Stage) (i a c : Prop)
    (h : MaySettle stage i a c) : stage = .earned := h.1

theorem no_repeat_earned_settlement (stage : Stage) (i a c : Prop) :
    ¬ MaySettle (afterSettlement stage) i a c := by
  intro h
  have hstage := h.1
  change Stage.paid = Stage.earned at hstage
  cases hstage

theorem no_settlement_with_hold (stage : Stage) (i a c : Prop) (hold : ¬ c) :
    ¬ MaySettle stage i a c := by
  intro h
  exact hold h.2.2.2

end SovereignConstitution

#print axioms SovereignConstitution.intersection_lower
#print axioms SovereignConstitution.intersection_byzantine_bound
#print axioms SovereignConstitution.no_conflicting_quorums
#print axioms SovereignConstitution.four_seat_safety
#print axioms SovereignConstitution.seven_seat_safety
#print axioms SovereignConstitution.vote_count_within_roster
#print axioms SovereignConstitution.no_fifth_old_vote
#print axioms SovereignConstitution.repair_is_minimum
#print axioms SovereignConstitution.no_extra_exceptional_appointments
#print axioms SovereignConstitution.no_repair_from_temporary_absence
#print axioms SovereignConstitution.minimum_does_not_depend_on_exclusion
#print axioms SovereignConstitution.repaired_but_still_no_decision
#print axioms SovereignConstitution.no_decision_without_fresh_votes
#print axioms SovereignConstitution.r318_example
#print axioms SovereignConstitution.allocation_exact
#print axioms SovereignConstitution.founder_exact
#print axioms SovereignConstitution.personal_not_institutional_issuance
#print axioms SovereignConstitution.security_purpose_only
#print axioms SovereignConstitution.purpose_budget_no_overspend
#print axioms SovereignConstitution.allocation_preservation
#print axioms SovereignConstitution.retirement_issuance_conservation
#print axioms SovereignConstitution.burn_never_reopens
#print axioms SovereignConstitution.full_lifetime_ceiling_no_reissue
#print axioms SovereignConstitution.paid_net_from_existing_money_first
#print axioms SovereignConstitution.earned_is_necessary
#print axioms SovereignConstitution.no_repeat_earned_settlement
#print axioms SovereignConstitution.no_settlement_with_hold
