import NativeCrossRound

namespace Evolution.Correspondence

/-- A supplied proof has already passed cryptographic verification and is
    summarized by its round, phase and committed value. -/
def givenCert (proof : Option (Vote Nat)) (r v : Nat) : Prop :=
  proof = some ⟨r, .prevote, v⟩

def fresh (prior : List (Vote Nat)) (v : Vote Nat) (proof : Option (Vote Nat)) : Bool :=
  match v.phase with
  | .precommit => proof == some ⟨v.round, .prevote, v.value⟩
  | .prevote =>
    match lastLock prior with
    | none => true
    | some l =>
      v.value == l.value || match proof with
        | none => false
        | some e => e.phase == .prevote && e.value == v.value &&
            decide (l.round ≤ e.round) && decide (e.round < v.round)

theorem fresh_iff_permits (prior : List (Vote Nat)) (v : Vote Nat) (proof : Option (Vote Nat)) :
    fresh prior v proof = true ↔ permits (givenCert proof) prior v := by
  cases v with
  | mk r phase value =>
    cases phase with
    | precommit => simp [fresh, permits, givenCert]
    | prevote =>
      cases hl : lastLock prior with
      | none => simp [fresh, permits, hl]
      | some l =>
        cases proof with
        | none => simp [fresh, permits, hl, givenCert]
        | some e =>
          cases e with
          | mk t phase u =>
            cases phase with
            | precommit => simp [fresh, permits, hl, givenCert]
            | prevote =>
              simp [fresh, permits, hl, givenCert]
              apply or_congr_right
              constructor
              · intro ⟨⟨uv, lower⟩, upper⟩
                exact ⟨t, lower, upper, rfl, uv⟩
              · intro ⟨j, lower, upper, eq, uv⟩
                subst j
                exact ⟨⟨uv, lower⟩, upper⟩

def expected (prior : List (Vote Nat)) (v : Vote Nat) (proof : Option (Vote Nat)) : Bool :=
  if prior.any (fun x => decide (v.round < x.round)) then false
  else if let some old := prior.find? (fun x => x.slot == v.slot) then old == v
  else prior.all (fun x => decide (x.slot < v.slot)) && fresh prior v proof

def journals : List (List (Vote Nat)) :=
  [[], [⟨0, .precommit, 0⟩, ⟨0, .prevote, 0⟩],
     [⟨2, .precommit, 1⟩, ⟨2, .prevote, 1⟩, ⟨0, .precommit, 0⟩, ⟨0, .prevote, 0⟩]]

def certificates : List (Option (Vote Nat)) :=
  [none, some ⟨0, .prevote, 0⟩, some ⟨1, .prevote, 1⟩, some ⟨2, .prevote, 1⟩,
   some ⟨1, .precommit, 1⟩]

end Evolution.Correspondence

open Evolution Evolution.Correspondence

def main : IO Unit := do
  for (state, journal) in journals.zipIdx.map Prod.swap do
    for r in List.range 4 do
      for (phase, id) in [Phase.prevote, Phase.precommit].zipIdx do
        for v in List.range 2 do
          for (cert, i) in certificates.zipIdx do
            let allow := expected journal ⟨r, phase, v⟩ cert
            IO.println s!"{state} {r} {id} {v} {i} {if allow then 1 else 0}"
