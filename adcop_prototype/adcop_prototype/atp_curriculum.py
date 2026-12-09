"""ATP topic crosswalk and official South African school-term pacing."""

from datetime import date


ATP_SOURCE = "2023/24 Multigrade Mathematics Annual Teaching Plans"
SCHOOL_CALENDAR_SOURCE = "https://www.education.gov.za/SchoolCalendar.aspx"

# National public-school term dates for the assessment year. Add a year only
# after its official calendar has been confirmed.
SCHOOL_TERMS = {
    2026: (
        (date(2026, 1, 14), date(2026, 3, 27)),
        (date(2026, 4, 8), date(2026, 6, 26)),
        (date(2026, 7, 21), date(2026, 9, 23)),
        (date(2026, 10, 6), date(2026, 12, 9)),
    ),
}

ATP_TERM_WEEKS = {
    "foundation": (10, 10, 11, 10),
    "senior": (11, 10, 10, 9),
}

# Each entry is (term, first ATP week, curriculum topic). Composite protocol
# blocks use the latest week of their included skills to avoid testing ahead.
ATP_PROTOCOL_TOPICS = {
    4: {
        "place_value": (1, 1, "Whole numbers: counting, ordering and place value"),
        "add_subtract": (1, 6, "Whole numbers: addition and subtraction"),
        "multiplication": (2, 1, "Whole numbers: multiplication"),
        "fractions": (3, 1, "Common fractions"),
        "patterns_measurement": (4, 3, "Patterns and perimeter/area"),
    },
    5: {
        "place_value": (1, 1, "Whole numbers: counting, ordering and place value"),
        "multiplication_division": (2, 4, "Whole numbers: multiplication and division"),
        "fractions": (3, 1, "Common fractions"),
        "patterns": (2, 8, "Geometric and numeric patterns"),
        "measurement": (4, 3, "Perimeter and area"),
    },
    6: {
        "multiplication_division": (2, 4, "Whole numbers: multiplication and division"),
        "fractions": (3, 1, "Common fractions"),
        "decimals": (3, 4, "Decimal fractions"),
        "ratio_percentage": (3, 1, "Fractions and percentages"),
        "patterns": (2, 8, "Geometric and numeric patterns"),
        "measurement_data": (4, 6, "Measurement and data handling"),
    },
    7: {
        "fractions_decimals": (1, 9, "Common and decimal fractions"),
        "percentages": (1, 1, "Whole numbers in financial contexts"),
        "integers": (1, 4, "Integers"),
        "ratio_rate": (1, 1, "Ratio and rate in whole-number contexts"),
        "algebra_patterns": (2, 4, "Numeric and geometric patterns"),
        "area_perimeter": (4, 5, "Area and perimeter of 2D shapes"),
        "data_handling": (3, 6, "Interpreting graphs"),
    },
    8: {
        "integers": (1, 4, "Integers"),
        "fractions_decimals_percentages": (1, 9, "Common and decimal fractions"),
        "exponents": (2, 1, "Exponents"),
        "ratio_proportion": (1, 1, "Ratio and rate in whole-number contexts"),
        "equations": (2, 7, "Algebraic expressions and equations"),
        "geometry": (4, 1, "Geometry of 2D shapes"),
        "data_handling": (3, 6, "Interpreting graphs"),
    },
    9: {
        "integer_fraction_fluency": (1, 8, "Integers and common fractions"),
        "exponents_order": (2, 1, "Exponents"),
        "ratio_proportion": (1, 1, "Ratio and rate in whole-number contexts"),
        "number_operations": (1, 1, "Whole-number operations"),
        "algebraic_expressions": (2, 7, "Algebraic expressions"),
        "equations": (3, 3, "Algebraic equations"),
        "pythagoras_prerequisites": (4, 6, "Theorem of Pythagoras"),
        "data_handling": (3, 6, "Interpreting graphs"),
    },
}

ATP_CHALLENGE_TOPICS = {
    4: ((1, 5, "Number sentences"),),
    5: ((1, 5, "Number sentences"),),
    6: ((1, 5, "Number sentences"),),
    7: ((2, 7, "Algebraic expressions"),),
    8: ((2, 7, "Algebraic expressions"), (4, 1, "Geometry of 2D shapes")),
    9: ((2, 7, "Algebraic expressions"),),
}

ATP_FLUENCY_TOPIC = (1, 1, "Whole-number calculations")


def atp_position_for_date(grade: int, assessment_date: date) -> tuple[int, int]:
    """Return the ATP term and week expected by an assessment date."""
    calendar = SCHOOL_TERMS.get(assessment_date.year)
    if calendar is None:
        raise ValueError(
            f"No confirmed South African school calendar is configured for "
            f"{assessment_date.year}."
        )
    if grade not in ATP_PROTOCOL_TOPICS:
        raise ValueError(f"No ATP protocol crosswalk is configured for Grade {grade}.")

    band = "foundation" if grade <= 6 else "senior"
    term_weeks = ATP_TERM_WEEKS[band]
    if assessment_date < calendar[0][0]:
        return 1, 0

    for index, (term_start, term_end) in enumerate(calendar):
        term = index + 1
        if assessment_date <= term_end:
            if assessment_date < term_start:
                return term - 1, term_weeks[term - 2]
            start_monday = term_start.toordinal() - term_start.weekday()
            assessment_monday = (
                assessment_date.toordinal() - assessment_date.weekday()
            )
            calendar_week = (assessment_monday - start_monday) // 7 + 1
            return term, min(calendar_week, term_weeks[index])

    return 4, term_weeks[3]


def topic_is_scheduled(
    grade: int,
    block_id: str,
    term: int,
    week: int,
) -> bool:
    topic = ATP_PROTOCOL_TOPICS.get(grade, {}).get(block_id)
    return bool(topic and (topic[0], topic[1]) <= (term, week))


def challenge_topic_is_scheduled(
    grade: int,
    index: int,
    term: int,
    week: int,
) -> bool:
    topics = ATP_CHALLENGE_TOPICS.get(grade, ())
    if index < 1 or index > len(topics):
        return False
    topic_term, topic_week, _ = topics[index - 1]
    return (topic_term, topic_week) <= (term, week)
