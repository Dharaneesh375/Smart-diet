import csv
from pathlib import Path
from statistics import mean

import streamlit as st

st.set_page_config(page_title="SmartDiet", page_icon="🥗", layout="wide")

BASE_DIR = Path(__file__).resolve().parent
FOOD_CSV = BASE_DIR / "foods.csv"

# -------------------- Styling --------------------
st.markdown(
    """
    <style>
    .hero {
        padding: 1.3rem 1.5rem;
        border-radius: 22px;
        background: linear-gradient(135deg, rgba(34,197,94,0.16), rgba(59,130,246,0.12));
        border: 1px solid rgba(148,163,184,0.25);
        margin-bottom: 1rem;
    }
    .hero h1 { margin: 0; font-size: 2.15rem; }
    .hero p { margin: 0.35rem 0 0 0; color: #475569; font-size: 1rem; }
    .mini-card {
        padding: 1rem 1rem;
        border-radius: 18px;
        background: rgba(255,255,255,0.76);
        border: 1px solid rgba(148,163,184,0.25);
        box-shadow: 0 8px 24px rgba(15,23,42,0.05);
        min-height: 92px;
    }
    .food-card {
        padding: 1rem 1.1rem;
        border-radius: 18px;
        border: 1px solid rgba(148,163,184,0.25);
        background: white;
        box-shadow: 0 10px 24px rgba(15,23,42,0.05);
        margin-bottom: 0.9rem;
    }
    .pill {
        display: inline-block;
        padding: 0.23rem 0.7rem;
        margin-right: 0.35rem;
        border-radius: 999px;
        background: #eff6ff;
        color: #1d4ed8;
        font-size: 0.82rem;
        font-weight: 600;
        margin-bottom: 0.25rem;
    }
    .pill.green { background: #ecfdf5; color: #166534; }
    .pill.orange { background: #fff7ed; color: #c2410c; }
    .pill.red { background: #fef2f2; color: #b91c1c; }
    .muted { color: #64748b; }
    .section-title { margin-top: 0.3rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


def load_foods(path: Path):
    items = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            row["calories"] = int(float(row["calories"]))
            row["fat_g"] = float(row["fat_g"])
            row["sugar_g"] = float(row["sugar_g"])
            row["protein_g"] = float(row["protein_g"])
            row["fiber_g"] = float(row["fiber_g"])
            row["sodium_mg"] = int(float(row["sodium_mg"]))
            items.append(row)
    return items


foods = load_foods(FOOD_CSV)
GOALS = ["Weight gain", "Weight loss", "Muscle gain", "Low sugar"]
GOAL_KEY = {
    "Weight gain": "weight_gain",
    "Weight loss": "weight_loss",
    "Muscle gain": "muscle_gain",
    "Low sugar": "low_sugar",
}

# session state
if "food_log" not in st.session_state:
    st.session_state.food_log = []  # list of dicts: food + qty + totals
if "plan" not in st.session_state:
    st.session_state.plan = []


# -------------------- Helpers --------------------
def goal_tip(goal_name: str, age: int, weight: float) -> str:
    if goal_name == "Weight gain":
        return f"For {age} years and {weight} kg, choose calorie-dense but healthy foods with nuts, dairy, grains, and good fats."
    if goal_name == "Weight loss":
        return f"For {age} years and {weight} kg, choose high-fiber, high-protein, lower-calorie meals."
    if goal_name == "Muscle gain":
        return f"For {age} years and {weight} kg, choose higher-protein meals with enough calories for recovery."
    return f"For {age} years and {weight} kg, avoid added sugar and pick fresh, high-fiber foods."


def calorie_target(goal_name: str, weight: float) -> int:
    base = 2000
    if goal_name == "Weight gain":
        return int(base + 350 + max(0, (weight - 60) * 10))
    if goal_name == "Weight loss":
        return int(base - 400 - max(0, (weight - 60) * 8))
    if goal_name == "Muscle gain":
        return int(base + 250 + max(0, (weight - 60) * 8))
    return int(base - 150)


def protein_target(goal_name: str, weight: float) -> int:
    if goal_name == "Muscle gain":
        return int(round(weight * 1.6))
    if goal_name == "Weight loss":
        return int(round(weight * 1.2))
    if goal_name == "Weight gain":
        return int(round(weight * 1.4))
    return int(round(weight * 1.0))


def sugar_limit(goal_name: str) -> int:
    return 20 if goal_name == "Low sugar" else 35


def fiber_target(goal_name: str) -> int:
    return 30 if goal_name != "Weight loss" else 28


def recommend_score(row, goal_name: str, age: int, weight: float) -> float:
    calories = float(row["calories"])
    fat = float(row["fat_g"])
    sugar = float(row["sugar_g"])
    protein = float(row["protein_g"])
    fiber = float(row["fiber_g"])
    sodium = float(row["sodium_mg"])

    if goal_name == "Weight gain":
        score = (0.030 * calories) + (0.80 * protein) + (0.55 * fat) + (0.20 * fiber) - (0.20 * sugar) - (0.0015 * sodium)
        if weight < 55:
            score += 0.7 if calories >= 250 else 0
    elif goal_name == "Weight loss":
        score = (-0.035 * calories) + (0.95 * protein) + (1.10 * fiber) - (0.35 * fat) - (0.60 * sugar) - (0.002 * sodium)
        if weight >= 75:
            score += 0.5 if calories <= 240 else -0.2
    elif goal_name == "Muscle gain":
        score = (1.60 * protein) + (0.010 * calories) + (0.30 * fiber) - (0.30 * sugar) - (0.12 * fat) - (0.0015 * sodium)
        if weight < 60:
            score += 0.3 if calories >= 220 else 0
    else:
        score = (-1.80 * sugar) + (0.60 * protein) + (0.80 * fiber) - (0.010 * calories) - (0.001 * sodium)
    return score


def nutrition_totals(rows):
    return {
        "calories": sum(float(r["calories"]) for r in rows),
        "protein_g": sum(float(r["protein_g"]) for r in rows),
        "fat_g": sum(float(r["fat_g"]) for r in rows),
        "sugar_g": sum(float(r["sugar_g"]) for r in rows),
        "fiber_g": sum(float(r["fiber_g"]) for r in rows),
        "sodium_mg": sum(float(r["sodium_mg"]) for r in rows),
    }


def make_plan(goal_name: str, age: int, weight: float):
    gk = GOAL_KEY[goal_name]
    filtered = [f for f in foods if f.get("goal") in (gk, "all")]
    ranked = sorted(filtered, key=lambda r: recommend_score(r, goal_name, age, weight), reverse=True)

    def pick(items, predicate):
        for item in items:
            if predicate(item):
                return item
        return items[0] if items else None

    breakfast = pick(ranked, lambda x: x["calories"] <= 280 or x["protein_g"] >= 10)
    lunch = pick(ranked, lambda x: x["calories"] >= 220 and x["calories"] <= 380)
    dinner = pick(ranked, lambda x: x["calories"] <= 320 and x["sugar_g"] <= 10)
    snack = pick(ranked, lambda x: x["calories"] <= 220 and x["protein_g"] >= 8)

    # fallbacks / de-dup
    plan = []
    for meal_name, item in [("Breakfast", breakfast), ("Lunch", lunch), ("Snack", snack), ("Dinner", dinner)]:
        if item and item not in [p["food"] for p in plan]:
            plan.append({"meal": meal_name, "food": item, "reason": f"Best fit for {goal_name.lower()}"})

    # fill missing slots with next best unique items
    for item in ranked:
        if len(plan) >= 4:
            break
        if item not in [p["food"] for p in plan]:
            meal_name = ["Breakfast", "Lunch", "Snack", "Dinner"][len(plan)]
            plan.append({"meal": meal_name, "food": item, "reason": f"Supports {goal_name.lower()}"})
    return ranked[:6], plan


# -------------------- UI --------------------
st.markdown(
    """
    <div class="hero">
        <h1>🥗 SmartDiet</h1>
        <p>Healthy food recommendations, AI meal planning, and calorie + nutrient tracking.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Your Profile")
    age = st.slider("Age", 10, 80, 20)
    weight = st.number_input("Weight (kg)", min_value=20.0, max_value=200.0, value=60.0, step=0.5)
    goal = st.selectbox("Health goal", GOALS)
    st.markdown("---")
    st.caption(goal_tip(goal, age, weight))
    daily_target = calorie_target(goal, weight)
    protein_goal = protein_target(goal, weight)
    sugar_goal = sugar_limit(goal)
    fiber_goal = fiber_target(goal)
    st.metric("Daily calorie target", f"{daily_target} kcal")

c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(f'<div class="mini-card"><strong>Goal</strong><br>{goal}</div>', unsafe_allow_html=True)
with c2:
    st.markdown(f'<div class="mini-card"><strong>Age</strong><br>{age} years</div>', unsafe_allow_html=True)
with c3:
    st.markdown(f'<div class="mini-card"><strong>Weight</strong><br>{weight} kg</div>', unsafe_allow_html=True)
with c4:
    st.markdown(f'<div class="mini-card"><strong>Protein target</strong><br>{protein_goal} g/day</div>', unsafe_allow_html=True)

# -------------------- Main tabs --------------------
tab1, tab2, tab3, tab4 = st.tabs(["Recommendations", "AI Diet Plan", "Calorie & Nutrients Calculator", "Daily Maintainer"])

with tab1:
    st.subheader("Recommended healthy foods")
    st.caption("Ranked for your selected goal.")
    ranked, plan = make_plan(goal, age, weight)
    st.session_state.plan = plan

    cuisine_filter = st.selectbox("Filter by cuisine", ["All"] + sorted({f["cuisine"] for f in foods}))
    filtered_ranked = ranked if cuisine_filter == "All" else [r for r in ranked if r["cuisine"] == cuisine_filter]

    for row in filtered_ranked[:5]:
        st.markdown('<div class="food-card">', unsafe_allow_html=True)
        left, right = st.columns([2.2, 1])
        with left:
            st.markdown(f"### {row['food_name']}")
            st.markdown(
                f"""
                <span class="pill">{row['cuisine']}</span>
                <span class="pill green">{row['goal'].replace('_', ' ').title()}</span>
                """,
                unsafe_allow_html=True,
            )
            st.write(f"**+ve:** {row['positive']}")
            st.write(f"**-ve:** {row['negative']}")
        with right:
            st.metric("Calories", f"{row['calories']} kcal")
            st.metric("Protein", f"{row['protein_g']} g")
            st.metric("Sugar", f"{row['sugar_g']} g")
        st.markdown("**Nutrition:**")
        n1, n2, n3, n4 = st.columns(4)
        n1.metric("Fat", f"{row['fat_g']} g")
        n2.metric("Fiber", f"{row['fiber_g']} g")
        n3.metric("Sodium", f"{row['sodium_mg']} mg")
        n4.metric("Sugar", f"{row['sugar_g']} g")
        st.markdown('</div>', unsafe_allow_html=True)

with tab2:
    st.subheader("AI Diet Plan")
    st.caption("Rule-based AI planner that selects meals from the nutrition database according to your goal.")
    ranked, plan = make_plan(goal, age, weight)
    if not plan:
        st.info("No diet plan available.")
    else:
        for item in plan:
            food = item["food"]
            st.markdown(f"### {item['meal']}: {food['food_name']}")
            st.write(item["reason"])
            cols = st.columns(5)
            cols[0].metric("Calories", f"{food['calories']} kcal")
            cols[1].metric("Protein", f"{food['protein_g']} g")
            cols[2].metric("Fat", f"{food['fat_g']} g")
            cols[3].metric("Sugar", f"{food['sugar_g']} g")
            cols[4].metric("Fiber", f"{food['fiber_g']} g")
            st.divider()

    st.write("**How it works:**")
    st.write("The planner scores each food using calories, protein, fiber, sugar, fat, and sodium.")
    st.write("It then selects the best option for breakfast, lunch, snack, and dinner based on your goal.")

with tab3:
    st.subheader("Calorie & Nutrients Calculator")
    st.caption("Select a food, choose quantity, and calculate nutrients instantly.")

    food_names = [f["food_name"] for f in foods]
    selected_name = st.selectbox("Choose food item", food_names)
    qty = st.slider("Quantity (servings)", 0.5, 5.0, 1.0, 0.5)
    selected = next(f for f in foods if f["food_name"] == selected_name)

    cal = round(selected["calories"] * qty, 1)
    protein = round(selected["protein_g"] * qty, 1)
    fat = round(selected["fat_g"] * qty, 1)
    sugar = round(selected["sugar_g"] * qty, 1)
    fiber = round(selected["fiber_g"] * qty, 1)
    sodium = round(selected["sodium_mg"] * qty, 1)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Calories", f"{cal} kcal")
    m2.metric("Protein", f"{protein} g")
    m3.metric("Fat", f"{fat} g")
    m4.metric("Sugar", f"{sugar} g")

    m5, m6 = st.columns(2)
    m5.metric("Fiber", f"{fiber} g")
    m6.metric("Sodium", f"{sodium} mg")

    if st.button("Add to daily log"):
        st.session_state.food_log.append({
            "food_name": selected_name,
            "qty": qty,
            "calories": cal,
            "protein_g": protein,
            "fat_g": fat,
            "sugar_g": sugar,
            "fiber_g": fiber,
            "sodium_mg": sodium,
        })
        st.success("Added to your daily log.")

    st.write("**Food details:**")
    st.write(f"Cuisine: {selected['cuisine']}")
    st.write(f"Positive: {selected['positive']}")
    st.write(f"Negative: {selected['negative']}")

with tab4:
    st.subheader("Daily Maintainer")
    st.caption("Tracks your logged foods and compares totals with your goal.")

    log = st.session_state.food_log
    if st.button("Clear daily log"):
        st.session_state.food_log = []
        st.rerun()

    if log:
        totals = {
            "calories": sum(i["calories"] for i in log),
            "protein_g": sum(i["protein_g"] for i in log),
            "fat_g": sum(i["fat_g"] for i in log),
            "sugar_g": sum(i["sugar_g"] for i in log),
            "fiber_g": sum(i["fiber_g"] for i in log),
            "sodium_mg": sum(i["sodium_mg"] for i in log),
        }
        c1, c2, c3 = st.columns(3)
        c1.metric("Logged calories", f"{totals['calories']} kcal")
        c2.metric("Logged protein", f"{totals['protein_g']} g")
        c3.metric("Logged sugar", f"{totals['sugar_g']} g")

        st.progress(min(1.0, totals['calories'] / daily_target if daily_target else 0))
        st.caption(f"Calories: {totals['calories']} / {daily_target} kcal")

        st.progress(min(1.0, totals['protein_g'] / protein_goal if protein_goal else 0))
        st.caption(f"Protein: {totals['protein_g']} / {protein_goal} g")

        st.progress(min(1.0, totals['sugar_g'] / sugar_goal if sugar_goal else 0))
        st.caption(f"Sugar: {totals['sugar_g']} / {sugar_goal} g")

        st.progress(min(1.0, totals['fiber_g'] / fiber_goal if fiber_goal else 0))
        st.caption(f"Fiber: {totals['fiber_g']} / {fiber_goal} g")

        st.write("**Logged items:**")
        for item in log:
            st.write(f"- {item['food_name']} × {item['qty']} → {item['calories']} kcal")
    else:
        st.info("No foods added yet. Use the nutrient calculator to add foods to your daily log.")

st.caption("SmartDiet uses a rule-based AI recommendation engine built with Python and Streamlit.")
