# legend/edit_profile.py
# Per-section edit forms for legends — each callable INDEPENDENTLY so the
# dashboard can drop any one of them inline under its matching display section.
#
# Each function renders ONE st.form + handles its own save. A save fires a PATCH
# carrying ONLY that section's slice; the backend merge endpoint handles partial
# payloads, so untouched data survives.
#
# LEGEND-SPECIFIC NOTES:
#   - position / school / graduationYear are the SAME columns athletes use, but
#     on a legend they mean *played / attended / graduated*, not currently enrolled.
#   - Mentorship data lives in the `mentorship` blob (NOT `recruiting` — that's coach).
#   - offTheField.occupation is a NESTED object. Backend merge is shallow, so we
#     always send the WHOLE occupation object (same workaround as socialLinks).

import streamlit as st
import pandas as pd
from utils.sports import SPORTS
import requests
from utils.auth import auth_headers
def _authpost(*a, **k):   k.setdefault('headers', auth_headers()); return requests.post(*a, **k)
def _authpatch(*a, **k):  k.setdefault('headers', auth_headers()); return requests.patch(*a, **k)
def _authdelete(*a, **k): k.setdefault('headers', auth_headers()); return requests.delete(*a, **k)

from utils.config import API_BASE
API_URL = API_BASE   # backend address now comes from utils/config.py

# -- Shared PATCH helper -------------------------------------------
def _patch(legend_id, payload, user):
    """Fire a PATCH with `payload`, refresh session on success. Returns True/False."""
    if not payload:
        st.info("No changes to save.")
        return False
    try:
        response = _authpatch(f"{API_URL}/api/legends/{legend_id}", json=payload)
        if response.status_code == 200:
            updated_user = response.json()
            # PATCH response drops `role` (not a DB column) — re-attach like auth.py does
            updated_user["role"] = user.get("role", "legend")
            st.session_state.user = updated_user
            st.session_state.role = updated_user["role"]
            st.success("✅ Saved!")
            st.switch_page("pages/RoleRouter.py")   # re-enter via the same path login uses
            return True
        else:
            # Show the backend's plain message ("Row 2: pick a sport"),
            # not the raw JSON. Fall back to the raw text if it isn't JSON.
            try:
                message = response.json().get("error") or response.text
            except (ValueError, AttributeError):
                message = response.text
            st.error(f"Couldn't save ({response.status_code}): {message}")
            return False
    except Exception as e:
        st.error(f"Couldn't reach the server: {e}")
        return False


def _legend_id(user):
    """Shared guard — returns the UUID or None (with an error shown)."""
    lid = user.get("id")
    if not lid:
        st.error("Can't edit: no legend ID in session. Try logging out and back in.")
    return lid


# ==================================================================
# ON THE FIELD  (the legend's playing career)
#   primarySport / position / school / graduationYear -> COLUMNS
#   highestLevelPlayed -> onTheField blob (narrative)
#   sportsPlayed -> full list replace; primary always included (built in the form)
# ==================================================================
def edit_on_the_field(user):
    legend_id = _legend_id(user)
    if not legend_id:
        return

    on_field        = user.get("onTheField", {})
    current_primary = user.get("primarySport")   or on_field.get("primarySport", "")
    current_pos     = user.get("position")       or ""
    current_school  = user.get("school")         or ""
    current_grad    = user.get("graduationYear")
    current_level   = on_field.get("highestLevelPlayed") or ""

    with st.form("edit_legend_onfield_form"):
        col1, col2 = st.columns(2)
        with col1:
                    # Open the dropdown on the legend's current sport.
            # Older accounts may hold a typed name that isn't on the list;
            # those get a "— Select —" start so the legend picks a real one.
            if current_primary in SPORTS:
                sport_options = SPORTS
                sport_index   = SPORTS.index(current_primary)
            else:
                sport_options = ["— Select —"] + SPORTS
                sport_index   = 0
            new_primary = st.selectbox("Primary sport", sport_options, index=sport_index)
            new_pos     = st.text_input("Position played", value=current_pos)
            new_school  = st.text_input("School attended", value=current_school)
        with col2:
            new_level = st.text_input("Highest level played", value=current_level,
                                      help="e.g. NCAA D1, NAIA, Professional")
            # Legends graduated in the past — range runs backward, not forward.
            new_grad  = st.number_input("Graduation year",
                                        value=int(current_grad) if current_grad else 2010,
                                        min_value=1900, max_value=2035, step=1)
                        # One box handles adding AND removing other sports.
            # The sportsPlayed column is the only source of truth (no blob fallback).
            current_sports = user.get("sportsPlayed") or []
            current_others = [s for s in current_sports if s != current_primary]
            new_others = st.multiselect("Other sports you played", SPORTS,
                                        default=[s for s in current_others if s in SPORTS],
                                        help="Add or remove sports beyond your primary")
        saved = st.form_submit_button("Save On The Field")

    if saved:
        payload = {}
        if new_primary != current_primary and new_primary != "— Select —":
            payload["primarySport"] = new_primary
        if new_pos != current_pos:
            payload["position"] = new_pos
        if new_school != current_school:
            payload["school"] = new_school
        if current_grad is None or int(new_grad) != int(current_grad):
            payload["graduationYear"] = int(new_grad)
        if new_level != current_level:
            payload["onTheField"] = {"highestLevelPlayed": new_level}
                # Rebuild the full list: primary first, then the others, no repeats.
        # Primary always stays in the list so sport searches find it.
        final_primary = payload.get("primarySport", current_primary)
        new_list = list(dict.fromkeys([final_primary] + new_others)) if final_primary else new_others
        if new_list != current_sports:
            payload["sportsPlayed"] = new_list
        _patch(legend_id, payload, user)


# ==================================================================
# CAREER HISTORY  (every school / team / sport a legend played for)
#   Lives in onTheField.careerHistory — a LIST of rows.
#   Lists REPLACE whole on save, so we always send every row.
#   st.data_editor sits INSIDE the form: adding, editing and deleting
#   rows does not rerun the page. Nothing saves until the button.
#   Levels must match CAREER_LEVELS in backend/utils/careerHistory.js.
# ==================================================================
CAREER_LEVELS = [
    "Youth", "Middle School", "High School", "Club",
    "Junior College", "College", "Semi-Pro", "Pro",
]
CAREER_COLUMNS = ["school", "team", "sport", "level", "yearsStart", "yearsEnd"]


def _career_cell(value):
    """Blank cells come back as None, NaN or "" — turn them all into None.
    Text gets trimmed; years become whole numbers."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        return value or None
    if pd.isna(value):
        return None
    return int(value)


def _career_rows(table):
    """Table -> list of clean row dicts. Fully blank rows are skipped."""
    rows = []
    for record in table.to_dict("records"):
        row = {col: _career_cell(record.get(col)) for col in CAREER_COLUMNS}
        if any(v is not None for v in row.values()):
            rows.append(row)
    return rows


def edit_career_history(user):
    legend_id = _legend_id(user)
    if not legend_id:
        return

    on_field   = user.get("onTheField", {}) or {}
    saved_rows = on_field.get("careerHistory") or []

    # Fixed columns, so the table looks right even with zero rows.
    table = pd.DataFrame(saved_rows, columns=CAREER_COLUMNS)
    for col in ["school", "team", "sport", "level"]:
        table[col] = table[col].astype("object")
    for col in ["yearsStart", "yearsEnd"]:
        table[col] = pd.to_numeric(table[col], errors="coerce").astype("Int64")

    max_year = pd.Timestamp.now().year + 1

    st.caption(
        "One row for each school or team you played for. "
        "Add a row with the + button above the table. To remove a row, check "
        "the box on its left, then press the trash icon. "
        "After typing in a cell, press Enter before you press Save."
    )
    with st.form("edit_legend_career_form"):
        edited = st.data_editor(
            table,
            num_rows="dynamic",
            hide_index=True,
            column_order=CAREER_COLUMNS,
            column_config={
                "school": st.column_config.TextColumn("School", max_chars=100),
                "team": st.column_config.TextColumn(
                    "Team", max_chars=100, help="Club or youth team, e.g. San Bruno Rams"),
                # Not required=True: Streamlit quietly DROPS a new row that is
                # missing a required cell, so the user's row would vanish.
                # The backend checks sport and answers "Row N: pick a sport".
                "sport": st.column_config.SelectboxColumn(
                    "Sport", options=SPORTS),
                "level": st.column_config.SelectboxColumn(
                    "Level", options=CAREER_LEVELS),
                "yearsStart": st.column_config.NumberColumn(
                    "Start year", min_value=1900, max_value=max_year, step=1, format="%d"),
                "yearsEnd": st.column_config.NumberColumn(
                    "End year", min_value=1900, max_value=max_year, step=1, format="%d"),
            },
        )
        saved = st.form_submit_button("Save Career History")

    if saved:
        before = _career_rows(table)
        after  = _career_rows(edited)
        if after == before:
            # Usually means a typed cell wasn't committed (no Enter) yet.
            st.info("No changes to save. If you just typed in a cell, "
                    "press Enter, then Save again.")
            return
        # Send the WHOLE list. The backend replaces it and checks every row.
        _patch(legend_id, {"onTheField": {"careerHistory": after}}, user)


# ==================================================================
# OFF THE FIELD  (bio + occupation + mentorship focus)
#   All narrative -> offTheField blob.
#   occupation is NESTED -> send the whole object every time (shallow merge).
# ==================================================================
def edit_off_the_field(user):
    legend_id = _legend_id(user)
    if not legend_id:
        return

    off_field  = user.get("offTheField", {})
    occupation = off_field.get("occupation", {}) or {}

    current_bio      = off_field.get("bio", "")
    current_focus    = ", ".join(off_field.get("mentorshipFocus", []) or [])
    current_role     = occupation.get("current", "")
    current_industry = occupation.get("industry", "")
    current_company  = occupation.get("company") or ""
    current_years    = occupation.get("yearsInField", "")
    current_path     = occupation.get("careerPath", "")
    current_network  = occupation.get("openToNetworking", True)

    with st.form("edit_legend_offfield_form"):
        new_bio = st.text_area("Bio", value=current_bio, height=100)

        st.markdown("**Occupation**")
        col1, col2 = st.columns(2)
        with col1:
            new_role     = st.text_input("Current role", value=current_role)
            new_industry = st.text_input("Industry", value=current_industry)
            new_company  = st.text_input("Company", value=current_company)
        with col2:
            new_years   = st.text_input("Years in field", value=current_years)
            new_path    = st.text_input("Career path", value=current_path)
            new_network = st.checkbox("Open to networking", value=bool(current_network))

        new_focus = st.text_input("Mentorship focus", value=current_focus,
                                  help="Comma-separated, e.g. distance running, recruiting navigation")
        saved = st.form_submit_button("Save Off The Field")

    if saved:
        blob = {}
        if new_bio != current_bio:
            blob["bio"] = new_bio

        focus_list = [f.strip() for f in new_focus.split(",") if f.strip()]
        if new_focus != current_focus:
            blob["mentorshipFocus"] = focus_list

        # Occupation: if ANY sub-field changed, resend the WHOLE object.
        # The backend merge is shallow — a partial occupation would wipe
        # the keys we left out. Same workaround athlete uses for socialLinks.
        occupation_changed = (
            new_role     != current_role     or
            new_industry != current_industry or
            new_company  != current_company  or
            new_years    != current_years    or
            new_path     != current_path     or
            new_network  != current_network
        )
        if occupation_changed:
            blob["occupation"] = {
                "current": new_role,
                "industry": new_industry,
                "company": new_company or None,
                "yearsInField": new_years,
                "careerPath": new_path,
                "openToNetworking": new_network,
            }

        _patch(legend_id, {"offTheField": blob} if blob else {}, user)


# ==================================================================
# MENTORSHIP  (the legend↔athlete blob — NOT `recruiting`)
#   athletesMentored / legendConnections are system-managed lists;
#   the legend only controls capacity, style, and active status here.
# ==================================================================
def edit_mentorship(user):
    legend_id = _legend_id(user)
    if not legend_id:
        return

    mentorship     = user.get("mentorship", {}) or {}
    current_active = mentorship.get("isActiveMentor", True)
    current_max    = mentorship.get("maxMentees", 5)
    current_style  = mentorship.get("mentorshipStyle", "")

    with st.form("edit_legend_mentorship_form"):
        col1, col2 = st.columns(2)
        with col1:
            new_active = st.checkbox("Currently accepting mentees", value=bool(current_active))
            new_max    = st.number_input("Mentee capacity",
                                         value=int(current_max) if current_max else 5,
                                         min_value=0, max_value=50, step=1)
        with col2:
            new_style = st.text_input("Mentorship style", value=current_style,
                                      help="e.g. direct, hands-off, weekly check-ins")
        saved = st.form_submit_button("Save Mentorship")

    if saved:
        blob = {}
        if new_active != current_active:
            blob["isActiveMentor"] = new_active
        if int(new_max) != int(current_max):
            blob["maxMentees"] = int(new_max)
        if new_style != current_style:
            blob["mentorshipStyle"] = new_style

        _patch(legend_id, {"mentorship": blob} if blob else {}, user)

# ==================================================================
# MEDIA ARCHIVE CRUD — video upload + delete + edit-title
# Mirrors athlete highlights. Writes to onTheField.mediaArchive via
# /api/legends/:id/media. Upload is two-step (file → attach clip);
# delete + edit-title are free for all tiers.
# ==================================================================
def upload_media(user):
    lid = _legend_id(user)
    if not lid:
        return

    current = len(user.get("onTheField", {}).get("mediaArchive", []))
    st.caption(f"{current} clips in your archive — unlimited for Legends.")

    title = st.text_input("Clip title", key="media_title", placeholder="e.g. State final, 2009")
    video_file = st.file_uploader(
        "Choose a video", type=["mp4", "mov", "webm"], key="media_file"
    )

    if st.button("Add to Media Archive", key="media_submit"):
        if not video_file:
            st.warning("Pick a video file first.")
            return
        try:
            # Step 1: upload the file to disk, get back a URL.
            files = {"video": (video_file.name, video_file.getvalue())}
            up = _authpost(f"{API_URL}/api/legends/{lid}/media/upload", files=files)
            if up.status_code != 200:
                st.error(f"Upload failed ({up.status_code}): {up.text}")
                return
            clip_url = up.json()["url"]

            # Step 2: attach the clip to the legend's mediaArchive.
            attach = _authpost(
                f"{API_URL}/api/legends/{lid}/media",
                json={"title": title or "Untitled", "url": clip_url},
            )
            if attach.status_code == 403:   # tier gate — an upgrade moment, not an error
                info = attach.json()
                st.warning(
                    f"🔒 You've reached the **{info.get('tier', tier)}** limit "
                    f"of {info.get('limit', limit)} clips. Upgrade to add more."
                )
                return
            if attach.status_code != 200:
                st.error(f"Attach failed ({attach.status_code}): {attach.text}")
                return

            updated_user = attach.json()
            updated_user["role"] = user.get("role", "legend")
            st.session_state.user = updated_user
            st.session_state.role = updated_user["role"]
            st.success("✅ Media added!")
            st.switch_page("pages/RoleRouter.py")
        except Exception as e:
            st.error(f"Couldn't reach the server: {e}")


def delete_media(user, url):
    lid = _legend_id(user)
    if not lid:
        return
    try:
        r = _authdelete(f"{API_URL}/api/legends/{lid}/media", json={"url": url})
        if r.status_code == 200:
            updated = r.json()
            updated["role"] = user.get("role", "legend")
            st.session_state.user = updated
            st.session_state.role = updated["role"]
            st.success("🗑 Media deleted.")
            st.switch_page("pages/RoleRouter.py")
        else:
            st.error(f"Delete failed ({r.status_code}): {r.text}")
    except Exception as e:
        st.error(f"Couldn't reach the server: {e}")


def edit_media_title(user, url, new_title):
    lid = _legend_id(user)
    if not lid:
        return
    try:
        r = _authpatch(
            f"{API_URL}/api/legends/{lid}/media",
            json={"url": url, "title": new_title},
        )
        if r.status_code == 200:
            updated = r.json()
            updated["role"] = user.get("role", "legend")
            st.session_state.user = updated
            st.session_state.role = updated["role"]
            st.success("✏️ Title updated.")
            st.switch_page("pages/RoleRouter.py")
        else:
            st.error(f"Update failed ({r.status_code}): {r.text}")
    except Exception as e:
        st.error(f"Couldn't reach the server: {e}")
