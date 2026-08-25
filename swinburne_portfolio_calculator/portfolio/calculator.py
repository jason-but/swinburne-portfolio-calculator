from .portfoliorubric import PortfolioRubric

class PortfolioCalculator:
    def __init__(self, rubric: PortfolioRubric):
        self.rubric = rubric

    def _compute(self, scores: dict[str, int]):
        print(f'Calculating score for {scores}')
        print(f'Using assessment rubrics: {self.rubric.assessments}')

        # Calculate the base score achieved for all assessments
        task_eligibility = {name: rubric.eligibility[scores[name]] for name, rubric in self.rubric.assessments.items()}

        # Get raw base score (lowest eligible base mark)
        raw_base = min(task_eligibility.values())

        # Calculate the freespin base score
        actual_base = raw_base
        if self.rubric.freespin.enabled:
            all_base_values = list(task_eligibility.values())
            if min(all_base_values) > 0:
                # Student has passed, potential for a free spin

                # List of all base scores achieved for all items eligible for FreeSpin
                pool = [v for k, v in task_eligibility.items() if self.rubric.assessments[k].freespin_eligible]
                # List of all base scores achieved for all items NOT eligible for FreeSpin
                protected = [v for k, v in task_eligibility.items() if not self.rubric.assessments[k].freespin_eligible]

                match len(pool):
                    case 0:
                        # No items eligible for free spin, actual_base is unchanged
                        pass
                    case 1:
                        # Only one item eligible for free spin, actual_base is the minimum score from the non-eligible scores
                        actual_base = min(protected)
                    case _:
                        # Remove the lowest grade from pool and use along with protected to calculate the actual base score
                        actual_base = min(sorted(pool)[1], min(protected))

        #grade_label = self.rubric.grade_label[actual_base]

