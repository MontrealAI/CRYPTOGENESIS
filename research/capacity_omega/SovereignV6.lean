import Lean.Elab.Tactic.Omega

/- Exact-code correspondence target:
   MontrealAI/CRYPTOGENESIS a93b29922301099f4ffc07eec8412dd1275f0281
   evolution_registry.requirements/activate; capacity_v6_intent.validate_edge,
   descriptor_matches/verify_reservation/validate_meter;
   capacity_policy_v6.verify_policy/settle; native.apply.
   Model: only one v5 -> v6 edge. IDs and authorizations are ABSTRACT.
   No theorem establishes actual signatures, hashes, independent custody,
   storage metering, worker correctness, Python refinement or field readiness. -/
namespace SovereignV6

structure Checkpoint where
  chain : Nat
  height : Nat
  tip : Nat
  stateRoot : Nat
  descriptor : Nat
  history : List Nat
  supply : Nat
  deriving Repr

structure Motion where
  chain : Nat
  height : Nat
  parent : Nat
  priorRoot : Nat
  previous : Nat
  successor : Nat
  activation : Nat
  deriving Repr

/-- The admitted checks are supplied by predecessor verification.
    No boolean below constitutes a signature or independent evidence. -/
def Admitted (s : Checkpoint) (m : Motion)
    (governors reviewer exactV5 exactV6 valuelessTime qualified : Prop) : Prop :=
  governors ∧ reviewer ∧ exactV5 ∧ exactV6 ∧ valuelessTime ∧ qualified ∧
  m.chain = s.chain ∧ m.parent = s.tip ∧ m.priorRoot = s.stateRoot ∧
  m.previous = s.descriptor ∧ m.height = s.height + 1 ∧
  m.activation = m.height

def upgrade (s : Checkpoint) (m : Motion) (newTip newRoot : Nat) : Checkpoint :=
  { s with height := m.height, tip := newTip, stateRoot := newRoot,
           descriptor := m.successor, history := s.history ++ [newTip] }

theorem accepted_next_height (s : Checkpoint) (m : Motion)
    (g r p q t e : Prop) (h : Admitted s m g r p q t e)
    (tip root : Nat) :
    (upgrade s m tip root).height = s.height + 1 ∧ m.activation = s.height + 1 := by
  rcases h with ⟨_, _, _, _, _, _, _, _, _, _, hh, ha⟩
  exact ⟨hh, ha.trans hh⟩

theorem accepted_preserves_origin_supply_history (s : Checkpoint) (m : Motion)
    (tip root : Nat) :
    (upgrade s m tip root).chain = s.chain ∧
    (upgrade s m tip root).supply = s.supply ∧
    ∃ suffix : List Nat, (upgrade s m tip root).history = s.history ++ suffix := by
  exact ⟨rfl, rfl, [tip], rfl⟩

theorem stale_predecessor_refused (s : Checkpoint) (m : Motion)
    (g r p q t e : Prop) (bad : m.previous ≠ s.descriptor) :
    ¬ Admitted s m g r p q t e := by
  intro h
  rcases h with ⟨_, _, _, _, _, _, _, _, _, hp, _, _⟩
  exact bad hp

theorem altered_checkpoint_refused (s : Checkpoint) (m : Motion)
    (g r p q t e : Prop)
    (bad : m.parent ≠ s.tip ∨ m.priorRoot ≠ s.stateRoot) :
    ¬ Admitted s m g r p q t e := by
  intro h
  rcases h with ⟨_, _, _, _, _, _, _, hp, hs, _, _, _⟩
  cases bad with
  | inl b => exact b hp
  | inr b => exact b hs

theorem old_activation_refused (s : Checkpoint) (m : Motion)
    (g r p q t e : Prop) (bad : m.activation ≤ s.height) :
    ¬ Admitted s m g r p q t e := by
  intro h
  rcases h with ⟨_, _, _, _, _, _, _, _, _, _, hh, ha⟩
  omega

theorem no_authorization_bypass (s : Checkpoint) (m : Motion)
    (g r p q t e : Prop) (h : Admitted s m g r p q t e) :
    g ∧ r ∧ p ∧ q ∧ t ∧ e := by
  rcases h with ⟨hg, hr, hp, hq, ht, he, _⟩
  exact ⟨hg, hr, hp, hq, ht, he⟩

theorem unqualified_policy_refused (s : Checkpoint) (m : Motion)
    (g r p q t e : Prop) (bad : ¬ e) :
    ¬ Admitted s m g r p q t e := by
  intro h
  exact bad (no_authorization_bypass s m g r p q t e h).2.2.2.2.2

/-- Component-wise qualification relation in verify_policy. -/
def Qualified (tx blk measuredTx measuredBlk : Nat → Nat) : Prop :=
  (∀ d, tx d ≤ blk d) ∧ (∀ d, tx d ≤ measuredTx d) ∧
  (∀ d, blk d ≤ measuredBlk d)

theorem no_unqualified_resource (tx blk mt mb : Nat → Nat)
    (h : Qualified tx blk mt mb) (d : Nat) :
    tx d ≤ mt d ∧ tx d ≤ mb d :=
  ⟨h.2.1 d, Nat.le_trans (h.1 d) (h.2.2 d)⟩

/-- Fee prefund is debited before execution; actual charges must not exceed it.
    A separate source audit connects the fee collector to actual native state.
    These theorems do not assume a fiat exchange value. -/
def refund (prefund charged : Nat) := prefund - charged

theorem exact_fee_partition (prefund charged : Nat) (h : charged ≤ prefund) :
    charged + refund prefund charged = prefund := by
  unfold refund
  omega

theorem payer_debit_exact (balance prefund charged : Nat)
    (funded : prefund ≤ balance) (h : charged ≤ prefund) :
    balance - prefund + refund prefund charged = balance - charged := by
  unfold refund
  omega

theorem fee_only_conservation (balance collector prefund charged : Nat)
    (funded : prefund ≤ balance) (h : charged ≤ prefund) :
    (balance - prefund + refund prefund charged) + (collector + charged) =
    balance + collector := by
  unfold refund
  omega

theorem payment_fee_conservation (balance recipient collector prefund charged value : Nat)
    (funded : prefund + value ≤ balance) (h : charged ≤ prefund) :
    (balance - prefund - value + refund prefund charged) +
      (recipient + value) + (collector + charged) = balance + recipient + collector := by
  unfold refund
  omega

/-- Validated failed execution transfers neither value nor durable resources. 
    An actual worker outage is distinct from deterministic resource exhaustion. -/
inductive Outcome where
  | success | reverted | exhausted | unavailable
  deriving DecidableEq, Repr

def commitEffects : Outcome → Bool
  | .success => true
  | _ => false

def chargedFee (o : Outcome) (prefund actual : Nat) : Option Nat :=
  match o with
  | .success | .reverted => some actual
  | .exhausted => some prefund
  | .unavailable => none

theorem outage_not_settlement (prefund actual : Nat) :
    chargedFee .unavailable prefund actual = none ∧
    commitEffects .unavailable = false := ⟨rfl, rfl⟩

theorem exhaustion_rolls_back (prefund actual : Nat) :
    chargedFee .exhausted prefund actual = some prefund ∧
    refund prefund prefund = 0 ∧ commitEffects .exhausted = false := by
  exact ⟨rfl, Nat.sub_self _, rfl⟩

theorem revert_rolls_back (prefund actual : Nat) :
    chargedFee .reverted prefund actual = some actual ∧
    commitEffects .reverted = false := ⟨rfl, rfl⟩

/-- No overflow follows only when the checked native arithmetic accepts.
    This is not a claim about unchecked machine arithmetic. -/
def maxInt : Nat := 2^63 - 1
theorem checked_prefix_within_native_integer (a b cap : Nat)
    (h : a+b ≤ cap) (hc : cap ≤ maxInt) :
    a ≤ maxInt ∧ b ≤ maxInt ∧ a+b ≤ maxInt := by omega

end SovereignV6

#print axioms SovereignV6.accepted_next_height
#print axioms SovereignV6.accepted_preserves_origin_supply_history
#print axioms SovereignV6.stale_predecessor_refused
#print axioms SovereignV6.altered_checkpoint_refused
#print axioms SovereignV6.old_activation_refused
#print axioms SovereignV6.no_authorization_bypass
#print axioms SovereignV6.unqualified_policy_refused
#print axioms SovereignV6.no_unqualified_resource
#print axioms SovereignV6.exact_fee_partition
#print axioms SovereignV6.payer_debit_exact
#print axioms SovereignV6.fee_only_conservation
#print axioms SovereignV6.payment_fee_conservation
#print axioms SovereignV6.outage_not_settlement
#print axioms SovereignV6.exhaustion_rolls_back
#print axioms SovereignV6.revert_rolls_back
#print axioms SovereignV6.checked_prefix_within_native_integer
