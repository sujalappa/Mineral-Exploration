import re
import numpy as np
from config import EPS

# ==========================================================
# Clean Formula
# ==========================================================

def clean_formula(formula: str):

    formula = str(formula).strip()

    # Multiplication symbols
    formula = formula.replace("×", "*")
    formula = formula.replace("x", "*")
    formula = formula.replace("X", "*")

    # Power
    formula = formula.replace("^", "**")

    # Remove spaces
    formula = re.sub(r"\s+", "", formula)

    formula = re.sub(r'\]\s*[xX×]\s*\(', ')*(', formula)
    formula = formula.replace("[", "(")
    formula = formula.replace("]", ")")

    return formula


# ==========================================================
# Replace Constants
# ==========================================================

def replace_constants(formula):

    # SAVI constant
    formula = formula.replace("(1+L)", "(1+0.5)")
    formula = formula.replace("+L", "+0.5")
    formula = formula.replace("-L", "-0.5")

    formula = re.sub(r"\bL\b", "0.5", formula)

    return formula


# ==========================================================
# Replace Functions
# ==========================================================

def replace_functions(formula):

    replacements = {
        "sqrt": "np.sqrt",
        "log10": "np.log10",
        "log": "np.log",
        "exp": "np.exp",
        "sin": "np.sin",
        "cos": "np.cos",
        "tan": "np.tan",
        "abs": "np.abs",
    }

    for k, v in replacements.items():
        formula = re.sub(rf"\b{k}\b", v, formula)

    return formula


# ==========================================================
# Replace Band Tokens
# ==========================================================

def replace_band_tokens(formula):

    pattern = r'B(\d{1,3})'

    matches = sorted(
        set(re.findall(pattern, formula)),
        key=lambda x: int(x),
        reverse=True
    )

    for band in matches:

        idx = int(band) - 1

        formula = re.sub(
            rf'\bB{band}\b',
            f'radiance[:,{idx}]',
            formula
        )

    return formula


# ==========================================================
# Safe Division
# ==========================================================

def make_safe_division(formula):
    """
    Replace every division by adding EPS.

    A/B

    becomes

    A/(B+EPS)
    """

    while "/" in formula:

        pos = formula.find("/")

        left = formula[:pos]
        right = formula[pos + 1:]

        # denominator begins with bracket
        if right.startswith("("):

            depth = 1
            end = 1

            while depth:

                if right[end] == "(":
                    depth += 1
                elif right[end] == ")":
                    depth -= 1

                end += 1

            denom = right[:end]

            formula = (
                left
                + "/("
                + denom
                + f"+{EPS})"
                + right[end:]
            )

        else:

            m = re.match(r'([A-Za-z0-9_\[\],:\.]+)', right)

            denom = m.group(1)

            formula = (
                left
                + "/("
                + denom
                + f"+{EPS})"
                + right[len(denom):]
            )

        break

    return formula


# ==========================================================
# Parse Formula
# ==========================================================

def parse_formula(formula):

    formula = clean_formula(formula)

    formula = replace_constants(formula)

    formula = replace_functions(formula)

    formula = replace_band_tokens(formula)

    formula = make_safe_division(formula)

    return formula


# ==========================================================
# Evaluate Formula
# ==========================================================

def evaluate_formula(formula, radiance):

    expr = parse_formula(formula)

    return eval(expr, {"np": np, "radiance": radiance})


# ==========================================================
# TEST
# ==========================================================

if __name__ == "__main__":

    tests = [

        "(B150-B201)/(B150+B201)",

        "(1+L)*(B50-B31)/(B50+B31+L)",

        "sqrt(B150/B201)",

        "abs(B40-B30)",

        "log(B120/B110)",

    ]

    for t in tests:

        print("\n--------------------------------")

        print("Original : ", t)

        print("Parsed   : ", parse_formula(t))