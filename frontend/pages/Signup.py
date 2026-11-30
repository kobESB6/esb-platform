import streamlit as st
import time
from utils.auth import create_user, authenticate
from utils.sports import SPORTS as SPORTS_LIST, POSITIONS_BY_SPORT

st.set_page_config(page_title="Join ESB", layout="centered")

# Canonical sport list — single source so searchable columns stay consistent.
# Athlete & legend pick their OWN primarySport; coach picks their OWN coaching sport.
# No sport is ever assigned TO an athlete here — that ownership question belongs to
# the future coach-creates-athlete/roster subsystem, which must let athletes override.
SPORTS = ["— Select —"] + SPORTS_LIST

SPORTS = ["— Select —", "Football", "Basketball", "Baseball", "Soccer",
          "Track & Field", "Volleyball", "Softball", "Wrestling", "Tennis",
          "Golf", "Swimming", "Cross Country", "Lacrosse", "Other"]

# --- UI: Branding ---
st.image("media/esb_background.png", use_container_width=True)

# --- Custom Styling ---
st.markdown("""
    <style>
    .form-container {
        background-color: #ffffffdd;
        padding: 3rem;
        border-radius: 12px;
        box-shadow: 0 0 20px rgba(0,0,0,0.1);
        max-width: 600px;
        margin: 2rem auto;
        text-align: center;
    }
    .form-title {
        font-size: 2.5em;
        color: #FF6600;
        font-weight: bold;
        margin-bottom: 1rem;
    }
    .form-button {
        background-color: #FF6600;
        color: white;
        padding: 0.8rem 2rem;
        font-size: 1rem;
        font-weight: bold;
        border: none;
        border-radius: 6px;
        cursor: pointer;
        transition: all 0.3s ease;
    }
    .form-button:hover {
        background-color: #cc5200;
        transform: scale(1.05);
    }
    .login-link {
        display: block;
        margin-top: 1.5rem;
        font-size: 0.95rem;
        color: #003366;
        font-weight: bold;
    }
    </style>
""", unsafe_allow_html=True)

# --- Signup Form UI ---

st.markdown('<div class="form-title">Create Your ESB Account</div>', unsafe_allow_html=True)

# .strip() removes spaces at the start and end, so "  Big C  " saves as "Big C".
# A name that's only spaces becomes "", which the empty check below catches.
# --- Role choice: first thing on the page, big and clear ---
st.subheader("Who are you?", anchor=False)
role = st.radio(
    "Who are you?",
    ["Athlete", "Coach", "Legend"],
    index=None,
    horizontal=True,
    label_visibility="collapsed",
    captions=["I play a sport", "I coach a team", "I have a story to tell",]
)
# --- Athlete level: asked right away, before any personal info ---
athlete_level = None
if role == "Athlete":
    athlete_level = st.radio(
        "Where do you play right now?",
        ["Youth (under 13)", "High School", "College"],
        index=None,
        horizontal=True,
    )

# Youth is closed for now: show the message and stop the page here.
# No name, email, password, or Sign Up button ever shows, so nothing can save.
if athlete_level == "Youth (under 13)":
    st.info("A parent needs to create this account — coming soon.")
    if st.button("Already have an account? Log in here", key="youth_login"):
        st.switch_page("pages/Login.py")
    st.stop()

st.divider()

name = st.text_input("Full Name").strip()
username = st.text_input("Email").strip()   # " marcus@esb.com " → "marcus@esb.com"password 

password = st.text_input("Password", type="password")
st.caption("At least 15 characters. A short phrase works great, like: turkey day champs 1995")

# --- Role-specific fields (Signature A: the form owns role-shape) ---
extra = {}
# Turn the label people see into the value the backend expects.
if athlete_level == "High School":
    extra["athleteType"] = "highschool"
elif athlete_level == "College":
    extra["athleteType"] = "college"
if role == "Athlete":
    extra["primarySport"] = st.selectbox("Primary Sport", SPORTS)
    # Position comes from the sport registry, so it always matches the sport card.
    # Track & Field uses events, not positions (those are picked in the Track editor).
    if extra["primarySport"] == "Track & Field":
        sport_positions = []
    else:
        sport_positions = POSITIONS_BY_SPORT.get(extra["primarySport"], [])
    if sport_positions:
        extra["position"] = st.selectbox("Position (optional)", ["— Select —"] + sport_positions)
    extra["school"] = st.text_input("School")
    extra["graduationYear"] = st.number_input(
        "Graduation Year", min_value=1900, max_value=2035, value=2027, step=1
    )
elif role == "Coach":
    extra["school"] = st.text_input("School / Organization")
    extra["sport"] = st.selectbox("Sport", SPORTS)
    coach_type_label = st.radio(
        "Coaching Level", ["High School", "College"], horizontal=True
    )
    extra["coachType"] = "highschool" if coach_type_label == "High School" else "college"
elif role == "Legend":
    extra["primarySport"] = st.selectbox("Primary Sport", SPORTS)

if st.button("Sign Up", key="signup_button"):
    # Base validation — shared fields + a role selected
    if not name or not username or not password or role not in ["Athlete", "Coach", "Legend"]:
        st.warning("Please fill in all fields and select a role.")
    # Sport must be an actual pick, not the placeholder
    elif role == "Athlete" and "athleteType" not in extra:
        st.warning("Please pick where you play right now: High School or College.")
    elif extra.get("primarySport") == "— Select —" or extra.get("sport") == "— Select —":
        st.warning("Please select a sport.")
    # Role-specific text fields must be non-empty
    elif any(isinstance(v, str) and not v.strip() for v in extra.values()):
               st.warning("Please fill in all fields for your role.")
    elif "@" not in username or " " in username or "." not in username.split("@")[-1]:
        st.warning("Please enter a real email address, like name@example.com")
    elif len(password) < 15:
        st.warning("Password must be at least 15 characters. A short phrase works great.")
    else:
        # create_user returns (user, error). error tells us WHY it failed.
                # Position is optional: never save the "— Select —" placeholder.
        if extra.get("position") == "— Select —":
            extra.pop("position")
        created, error = create_user(username, password, name, role.lower(), extra)
        if created:
            # Log the new account in exactly like Login.py does,
            # so the session gets the user AND the token that edits need.
            user, token = authenticate(username, password)
            st.session_state.user = user
            st.session_state.token = token
            st.session_state.logged_in = True
            st.session_state.role = role.lower()
            st.success(f"Welcome to ESB, {name}!")
            with st.spinner("Redirecting..."):
                time.sleep(1.5)
            st.switch_page("pages/RoleRouter.py")  # ✅ Use central router
        elif error == "unreachable":
            st.error("Can't reach ESB right now. Please try again in a few minutes.")
        elif error == "duplicate":
            st.error("An account with this email already exists. Try logging in instead.")
        else:
            st.error("Something went wrong creating your account. Please try again.")


# --- Login redirect button ---
if st.button("Already have an account? Log in here"):
    st.switch_page("pages/Login.py")
