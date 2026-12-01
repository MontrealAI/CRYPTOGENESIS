import Std.Tactic

namespace Emergence

def tally : Nat → (Nat → Bool) → Nat
  | 0, _ => 0
  | n + 1, p => tally n p + if p n then 1 else 0

theorem tally_le_seats (n : Nat) (p : Nat → Bool) : tally n p ≤ n := by
  induction n with
  | zero => simp [tally]
  | succ n ih =>
    cases hp : p n <;> simp [tally, hp] <;> omega

theorem tally_mono (n : Nat) (p q : Nat → Bool)
    (implies : ∀ i, p i = true → q i = true) : tally n p ≤ tally n q := by
  induction n with
  | zero => simp [tally]
  | succ n ih =>
    cases hp : p n
    · cases hq : q n <;> simp [tally, hp, hq] <;> omega
    · have hq := implies n hp
      simp [tally, hp, hq]
      omega

theorem inclusion_exclusion (n : Nat) (l r : Nat → Bool) :
    tally n l + tally n r =
      tally n (fun i => l i || r i) + tally n (fun i => l i && r i) := by
  induction n with
  | zero => simp [tally]
  | succ n ih =>
    cases hl : l n <;> cases hr : r n <;> simp [tally, hl, hr] <;> omega

theorem overlap_lower_bound {n q : Nat} (l r : Nat → Bool)
    (left : q ≤ tally n l) (right : q ≤ tally n r) :
    2 * q ≤ n + tally n (fun i => l i && r i) := by
  have hu := tally_le_seats n (fun i => l i || r i)
  have he := inclusion_exclusion n l r
  omega

/-- A shared seat on conflicting same-parent, same-round certificates must
    violate the relevant non-equivocation assumption on one of their routes. -/
theorem no_conflict_with_union_budget {n q f : Nat} (l r faulty : Nat → Bool)
    (left : q ≤ tally n l) (right : q ≤ tally n r)
    (conflict : ∀ i, (l i && r i) = true → faulty i = true)
    (budget : tally n faulty ≤ f) (margin : n + f < 2 * q) : False := by
  have overlap := overlap_lower_bound l r left right
  have limit := tally_mono n (fun i => l i && r i) faulty conflict
  omega

theorem four_validator_bound (l r faulty : Nat → Bool)
    (left : 3 ≤ tally 4 l) (right : 3 ≤ tally 4 r)
    (conflict : ∀ i, (l i && r i) = true → faulty i = true)
    (budget : tally 4 faulty ≤ 1) : False :=
  no_conflict_with_union_budget l r faulty left right conflict budget (by decide)

theorem seven_validator_bound (l r faulty : Nat → Bool)
    (left : 5 ≤ tally 7 l) (right : 5 ≤ tally 7 r)
    (conflict : ∀ i, (l i && r i) = true → faulty i = true)
    (budget : tally 7 faulty ≤ 2) : False :=
  no_conflict_with_union_budget l r faulty left right conflict budget (by decide)

def routeA (i : Nat) : Bool := i == 0
def routeB (i : Nat) : Bool := i == 1
def leftFour (i : Nat) : Bool := i == 0 || i == 1 || i == 2
def rightFour (i : Nat) : Bool := i == 0 || i == 1 || i == 3

/-- Bounding each route alone leaves a counterexample to the union premise. -/
theorem per_route_budget_does_not_supply_union_bound :
    tally 4 routeA = 1 ∧ tally 4 routeB = 1 ∧
    tally 4 leftFour = 3 ∧ tally 4 rightFour = 3 ∧
    tally 4 (fun i => leftFour i && rightFour i) = 2 ∧
    tally 4 (fun i => routeA i || routeB i) = 2 := by decide

#print axioms overlap_lower_bound
#print axioms no_conflict_with_union_budget
#print axioms four_validator_bound
#print axioms seven_validator_bound
#print axioms per_route_budget_does_not_supply_union_bound

end Emergence
