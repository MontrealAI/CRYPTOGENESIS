import Lean.Elab.Tactic.Omega

/-!
# SOVEREIGN CAPACITY Ω — mathematical policy core

This file concerns unbounded natural-number resource accounting. It is not a
proof of native Python equivalence, worker metering, evidence authentication,
constitutional authority, Ethereum transaction semantics, or physical capacity.
Actual finite integer encoding must separately prove no overflow.
-/

namespace SovereignCapacity

inductive Mode where
  | ethereum
  | native
  deriving DecidableEq, Repr

inductive Resource where
  | gas
  | wireBytes
  | calldataBytes
  | accountReads
  | accountWrites
  | slotReads
  | slotWrites
  | stateReplyBytes
  | logBytes
  | returnBytes
  | storageGrowthBytes
  | runtimeCodeBytes
  deriving DecidableEq, Repr

abbrev Vec := Resource → Nat

def resources : List Resource :=
  [.gas, .wireBytes, .calldataBytes, .accountReads, .accountWrites,
   .slotReads, .slotWrites, .stateReplyBytes, .logBytes, .returnBytes,
   .storageGrowthBytes, .runtimeCodeBytes]

theorem every_resource_counted (d : Resource) : d ∈ resources := by
  cases d <;> simp [resources]

def VLe (a b : Vec) : Prop := ∀ d, a d ≤ b d
def addVec (a b : Vec) : Vec := fun d => a d + b d

theorem vec_le_trans {a b c : Vec} (hab : VLe a b) (hbc : VLe b c) :
    VLe a c := by
  intro d
  exact Nat.le_trans (hab d) (hbc d)

def eip7825 : Nat := 2 ^ 24

def gasFrontier (mode : Mode) (measured block overhead : Nat) : Nat :=
  let available := min measured (block - overhead)
  match mode with
  | .native => available
  | .ethereum => min available eip7825

private theorem leMin {x a b : Nat} (ha : x ≤ a) (hb : x ≤ b) :
    x ≤ min a b := by
  rw [Nat.min_def]
  split <;> assumption

theorem gas_frontier_measured (mode : Mode) (m b o : Nat) :
    gasFrontier mode m b o ≤ m := by
  cases mode with
  | ethereum =>
    exact Nat.le_trans (Nat.min_le_left _ _) (Nat.min_le_left _ _)
  | native =>
    exact Nat.min_le_left _ _

theorem gas_frontier_remaining (mode : Mode) (m b o : Nat) :
    gasFrontier mode m b o ≤ b - o := by
  cases mode with
  | ethereum =>
    exact Nat.le_trans (Nat.min_le_left _ _) (Nat.min_le_right _ _)
  | native =>
    exact Nat.min_le_right _ _

theorem gas_frontier_block (mode : Mode) (m b o : Nat) (ho : o ≤ b) :
    gasFrontier mode m b o + o ≤ b := by
  have h := gas_frontier_remaining mode m b o
  omega

theorem ethereum_frontier_cap (m b o : Nat) :
    gasFrontier .ethereum m b o ≤ eip7825 :=
  Nat.min_le_right _ _

/-- The frontier is the greatest admissible gas value under these assumptions. -/
theorem gas_frontier_maximal (mode : Mode) (m b o g : Nat)
    (hm : g ≤ m) (hb : g + o ≤ b)
    (he : mode = .ethereum → g ≤ eip7825) :
    g ≤ gasFrontier mode m b o := by
  have hr : g ≤ b - o := by omega
  cases mode with
  | ethereum =>
    exact leMin (leMin hm hr) (he rfl)
  | native =>
    exact leMin hm hr

/-- No mathematical fixed native gas cap: any N is attainable *conditionally*
    when measured capacity is N and authenticated block capacity includes N. -/
theorem native_frontier_unbounded (n o : Nat) :
    gasFrontier .native n (n + o) o = n := by
  have hr : n + o - o = n := by omega
  simp [gasFrontier, hr]

theorem native_can_exceed_ethereum (o : Nat) :
    eip7825 < gasFrontier .native (eip7825 + 1) (eip7825 + 1 + o) o := by
  rw [native_frontier_unbounded]
  omega

/-- Full vector frontier: only the Ethereum gas coordinate is constrained by
    EIP-7825; all dimensions require measured capacity and block headroom. -/
def vectorFrontier
    (mode : Mode) (measured block overhead : Vec) : Vec :=
  fun d =>
    if d = .gas then gasFrontier mode (measured d) (block d) (overhead d)
    else min (measured d) (block d - overhead d)

theorem vector_frontier_measured
    (mode : Mode) (m b o : Vec) :
    VLe (vectorFrontier mode m b o) m := by
  intro d
  by_cases hd : d = .gas
  · subst d
    simpa [vectorFrontier] using
      gas_frontier_measured mode (m .gas) (b .gas) (o .gas)
  · simp only [vectorFrontier, if_neg hd]
    exact Nat.min_le_left _ _

theorem vector_frontier_block
    (mode : Mode) (m b o : Vec) (ho : VLe o b) :
    VLe (addVec (vectorFrontier mode m b o) o) b := by
  intro d
  have h0 := ho d
  by_cases hd : d = .gas
  · subst d
    simpa [addVec, vectorFrontier] using
      gas_frontier_block mode (m .gas) (b .gas) (o .gas) h0
  · simp only [addVec, vectorFrontier, if_neg hd]
    have h := Nat.min_le_right (m d) (b d - o d)
    omega

theorem vector_frontier_maximal
    (mode : Mode) (m b o proposed : Vec)
    (hm : VLe proposed m) (hb : VLe (addVec proposed o) b)
    (he : mode = .ethereum → proposed .gas ≤ eip7825) :
    VLe proposed (vectorFrontier mode m b o) := by
  intro d
  have h1 := hm d
  have h2 : proposed d + o d ≤ b d := hb d
  by_cases hd : d = .gas
  · subst d
    simpa [vectorFrontier] using
      gas_frontier_maximal mode (m .gas) (b .gas) (o .gas)
        (proposed .gas) h1 h2 he
  · simp only [vectorFrontier, if_neg hd]
    have hr : proposed d ≤ b d - o d := by omega
    exact leMin h1 hr

/-- Each pair holds (actual authenticated counter, signed reservation). -/
def actualTotal : List (Vec × Vec) → Vec
  | [] => fun _ => 0
  | p :: ps => fun d => p.1 d + actualTotal ps d

def reservedTotal : List (Vec × Vec) → Vec
  | [] => fun _ => 0
  | p :: ps => fun d => p.2 d + reservedTotal ps d

theorem aggregate_le (xs : List (Vec × Vec)) :
    (∀ p, p ∈ xs → VLe p.1 p.2) → VLe (actualTotal xs) (reservedTotal xs) := by
  induction xs with
  | nil =>
    intro h d
    exact Nat.le_refl 0
  | cons p ps ih =>
    intro h d
    have hp : VLe p.1 p.2 := h p (by simp)
    have hs : ∀ q, q ∈ ps → VLe q.1 q.2 := by
      intro q hq
      exact h q (by simp [hq])
    change p.1 d + actualTotal ps d ≤ p.2 d + reservedTotal ps d
    exact Nat.add_le_add (hp d) (ih hs d)

/-- Declared reservation plus authenticated overhead fits the admitted vector;
    then verified actual use cannot exceed the block resource budget. -/
theorem block_no_overreservation
    (xs : List (Vec × Vec)) (overhead budget : Vec)
    (h : ∀ p, p ∈ xs → VLe p.1 p.2)
    (hb : VLe (addVec overhead (reservedTotal xs)) budget) :
    VLe (addVec overhead (actualTotal xs)) budget := by
  intro d
  have h1 := aggregate_le xs h d
  have h2 : overhead d + reservedTotal xs d ≤ budget d := hb d
  change overhead d + actualTotal xs d ≤ budget d
  exact Nat.le_trans (Nat.add_le_add (Nat.le_refl _) h1) h2

def weighted (rates usage : Vec) : List Resource → Nat
  | [] => 0
  | d :: ds => rates d * usage d + weighted rates usage ds

def fee (base : Nat) (rates usage : Vec) : Nat :=
  base + weighted rates usage resources

theorem weighted_monotone (rates a r : Vec) (h : VLe a r)
    (ds : List Resource) :
    weighted rates a ds ≤ weighted rates r ds := by
  induction ds with
  | nil =>
    exact Nat.le_refl 0
  | cons d ds ih =>
    change rates d * a d + weighted rates a ds ≤
      rates d * r d + weighted rates r ds
    exact Nat.add_le_add (Nat.mul_le_mul_left (rates d) (h d)) ih

theorem fee_no_overcharge (base : Nat) (rates a r : Vec)
    (h : VLe a r) : fee base rates a ≤ fee base rates r := by
  exact Nat.add_le_add (Nat.le_refl base) (weighted_monotone rates a r h resources)

def refund (base : Nat) (rates a r : Vec) : Nat :=
  fee base rates r - fee base rates a

theorem fee_conservation (base : Nat) (rates a r : Vec) (h : VLe a r) :
    fee base rates a + refund base rates a r = fee base rates r := by
  have hfee := fee_no_overcharge base rates a r h
  unfold refund
  omega

/-- Exhaustion can charge at most the original prefund; no extra debit. -/
theorem exhausting_reservation_refund_zero (base : Nat) (rates r : Vec) :
    refund base rates r r = 0 := by
  simp [refund]

end SovereignCapacity
#print axioms SovereignCapacity.every_resource_counted
#print axioms SovereignCapacity.vec_le_trans
#print axioms SovereignCapacity.gas_frontier_measured
#print axioms SovereignCapacity.gas_frontier_remaining
#print axioms SovereignCapacity.gas_frontier_block
#print axioms SovereignCapacity.ethereum_frontier_cap
#print axioms SovereignCapacity.gas_frontier_maximal
#print axioms SovereignCapacity.native_frontier_unbounded
#print axioms SovereignCapacity.native_can_exceed_ethereum
#print axioms SovereignCapacity.vector_frontier_measured
#print axioms SovereignCapacity.vector_frontier_block
#print axioms SovereignCapacity.vector_frontier_maximal
#print axioms SovereignCapacity.aggregate_le
#print axioms SovereignCapacity.block_no_overreservation
#print axioms SovereignCapacity.weighted_monotone
#print axioms SovereignCapacity.fee_no_overcharge
#print axioms SovereignCapacity.fee_conservation
#print axioms SovereignCapacity.exhausting_reservation_refund_zero
