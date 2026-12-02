namespace FrontierMathScope

def standardizedDegree : Nat := 256
def publishedMinimumDegree : Nat := 2 ^ 30

theorem deployedDegreeOutsidePremise : ¬ publishedMinimumDegree ≤ standardizedDegree := by
  decide

theorem largeDegreePremiseDoesNotImplyDeployedClaim :
    ¬ (∀ property : Nat → Prop,
      (∀ degree, publishedMinimumDegree ≤ degree → property degree) → property standardizedDegree) := by
  intro implied
  exact deployedDegreeOutsidePremise
    (implied (fun degree => publishedMinimumDegree ≤ degree) (fun _ withinScope => withinScope))

end FrontierMathScope

#print axioms FrontierMathScope.deployedDegreeOutsidePremise
#print axioms FrontierMathScope.largeDegreePremiseDoesNotImplyDeployedClaim
