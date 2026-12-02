# legend/dashboard.py
# Legend Dashboard — The Finished Product
# Giving back, celebrating legacy, mentoring the next generation

import streamlit as st
import requests
from legend.edit_profile import (
       edit_on_the_field,
    edit_career_history,
    edit_off_the_field,
    edit_mentorship,
    upload_media,
    delete_media,
    edit_media_title,
)

from utils.config import API_BASE
from utils.auth import logout
API_URL = f"{API_BASE}/api"
MEDIA_BASE = API_BASE   # backend origin that serves /uploads, from utils/config.py

def show_legend_dashboard():

    # ── Access Control ────────────────────────────────────────────
    if not st.session_state.get("logged_in") or st.session_state.get("role") != "legend":
        st.error("🔒 Access Denied. This dashboard is for Legends only.")
        st.stop()

    # ── Pull user data from session ───────────────────────────────
    user = st.session_state.get("user", {})
    user_name = user.get("name", "Legend")

    # ── Page Header ───────────────────────────────────────────────
    st.title("🏆 Legend Dashboard")
    st.markdown(f"Welcome back, **{(user_name or '').strip()}**!")
    st.markdown("*Providing Knowledge · Cultivating Passion · Advocates for Life*")
    st.markdown("---")

    # ── Progression Block ─────────────────────────────────────────
    progression = user.get("progression", {})
    if progression:
        rank = progression.get("rank", "Alumni")
        xp = progression.get("xp", 50)
        level = progression.get("level", 1)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Rank", rank)
        with col2:
            st.metric("Level", level)
        with col3:
            st.metric("XP", xp)
        st.markdown("---")

    # ── ON THE FIELD ──────────────────────────────────────────────
    st.subheader("🏟️ On The Field")

    on_field = user.get("onTheField", {})
    primary_sport = user.get("primarySport") or on_field.get("primarySport", "Not set")
    sports_played = user.get("sportsPlayed") or on_field.get("sportsPlayed", [])
    highest_level = on_field.get("highestLevelPlayed") or "Not set"
    position   = user.get("position") or "Not set"
    school     = user.get("school") or "Not set"
    grad_year  = user.get("graduationYear") or "Not set"

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"**Primary Sport:** {primary_sport}")
        st.markdown(f"**Highest Level:** {highest_level}")
        st.markdown(f"**Position:** {position}")
    with col2:
        st.markdown(f"**Sports Played:** {', '.join(sports_played) if sports_played else 'Not set'}")
        st.markdown(f"**School:** {school}")
        st.markdown(f"**Graduation Year:** {grad_year}")
    career_history = on_field.get("careerHistory", [])
    if career_history:
        for entry in career_history:
            # Show only the parts that are filled in, joined with " · ".
            start, end = entry.get("yearsStart"), entry.get("yearsEnd")
            if start and end:
                years = f"{start}–{end}"
            else:
                years = str(start or end or "")
            parts = [entry.get("school"), entry.get("team"), entry.get("sport"),
                     entry.get("level"), years]
            st.markdown("- " + " · ".join(p for p in parts if p))
    else:
        st.info("No career history added yet.")

    st.markdown("**🎥 Media Archive**")
    media_archive = on_field.get("mediaArchive", [])
    if media_archive:
        for item in media_archive:
            url = item.get("url", "")
            title = item.get("title", "Untitled")
            # Clips store a RELATIVE url (/uploads/...); the backend serves them
            # at MEDIA_BASE. Build an absolute URL so the inline preview AND the
            # title link resolve to the API host, not the Streamlit host.
                        # R2 clips arrive with a fresh signed playUrl (good for 1 hour).
            # Old disk clips have no playUrl, so they still use MEDIA_BASE.
            full_url = item.get("playUrl") or (url if url.startswith("http") else f"{MEDIA_BASE}{url}")
            edit_key = f"editing_media_{url}"
            confirm_key = f"confirming_del_media_{url}"

            thumb_col, body_col = st.columns([1, 3])
            with thumb_col:
                if url:
                    st.video(full_url)   # poster frame = thumbnail; plays on click
            with body_col:
                col_title, col_edit, col_del = st.columns([6, 1, 1])
                with col_title:
                    st.markdown(f"[{title}]({full_url})")
                with col_edit:
                    if st.button("✏️", key=f"editbtn_media_{url}"):
                        st.session_state[edit_key] = True
                with col_del:
                    if st.button("🗑", key=f"delbtn_media_{url}"):
                        st.session_state[confirm_key] = True

                # Edit-title field — appears when ✏️ clicked
                if st.session_state.get(edit_key):
                    new_title = st.text_input("New title", value=title, key=f"newtitle_media_{url}")
                    c1, c2 = st.columns([1, 1])
                    with c1:
                        if st.button("Save", key=f"savetitle_media_{url}"):
                            edit_media_title(user, url, new_title)
                    with c2:
                        if st.button("Cancel", key=f"canceltitle_media_{url}"):
                            st.session_state[edit_key] = False
                            st.rerun()

                # Delete confirmation — appears when 🗑 clicked
                if st.session_state.get(confirm_key):
                    st.warning(f"Delete **{title}**? This can't be undone.")
                    c1, c2 = st.columns([1, 1])
                    with c1:
                        if st.button("Yes, delete", key=f"confirmdel_media_{url}"):
                            delete_media(user, url)
                    with c2:
                        if st.button("Keep it", key=f"keepdel_media_{url}"):
                            st.session_state[confirm_key] = False
                            st.rerun()
    else:
        st.info("No media uploaded yet.")
    with st.expander("🎥 Add Media"):
        upload_media(user)

    with st.expander("✏️ Edit On The Field"):
        edit_on_the_field(user)

    with st.expander("✏️ Edit Career History"):
        edit_career_history(user)

    st.markdown("---")


    # ── IN THE CLASSROOM ──────────────────────────────────────────
    st.subheader("📚 In The Classroom")

    in_class = user.get("inTheClassroom", {})
    colleges = in_class.get("collegesAttended", [])
    high_schools = in_class.get("highSchoolsAttended", [])

    st.markdown("**High Schools Attended**")
    if high_schools:
        for hs in high_schools:
            st.markdown(f"- {hs.get('school')} · {hs.get('sport')} · {hs.get('years')}")
    else:
        st.info("No high school history added yet.")

    st.markdown("**Colleges Attended**")
    if colleges:
        for college in colleges:
            st.markdown(f"- {college.get('school')} · {college.get('degree')} · {college.get('years')}")
    else:
        st.info("No college history added yet.")

    st.markdown("---")

    # ── OFF THE FIELD ─────────────────────────────────────────────
    st.subheader("🌍 Off The Field")

    off_field = user.get("offTheField", {})
    bio = off_field.get("bio", "")
    occupation = off_field.get("occupation", {}) or {}
    mentorship_focus = off_field.get("mentorshipFocus", [])

    if bio:
        st.markdown(f"**Bio:** {bio}")

    role     = occupation.get("current") or ""
    industry = occupation.get("industry") or ""
    company  = occupation.get("company") or ""
    years    = occupation.get("yearsInField") or ""
    path     = occupation.get("careerPath") or ""
    network  = occupation.get("openToNetworking")

    # Current Role — only join with "at" when there's an employer to show.
    employer = company or industry
    if role and employer:
        st.markdown(f"**Current Role:** {role} at {employer}")
    elif role:
        st.markdown(f"**Current Role:** {role}")
    elif employer:
        st.markdown(f"**Current Role:** {employer}")

    if industry:
        st.markdown(f"**Industry:** {industry}")
    if company:
        st.markdown(f"**Company:** {company}")
    if years:
        st.markdown(f"**Years in Field:** {years}")
    if path:
        st.markdown(f"**Career Path:** {path}")
    if network is not None:
        st.markdown(f"**Open to Networking:** {'Yes' if network else 'No'}")

    if mentorship_focus:
        st.markdown(f"**Mentorship Focus:** {', '.join(mentorship_focus)}")

    with st.expander("✏️ Edit Off The Field"):
        edit_off_the_field(user)


    st.markdown("---")

    # ── MENTORSHIP ────────────────────────────────────────────────
    st.subheader("👥 Mentorship")

    mentorship = user.get("mentorship", {})
    athletes_mentored = mentorship.get("athletesMentored", [])
    legend_connections = mentorship.get("legendConnections", [])
    max_mentees = mentorship.get("maxMentees", 5)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Athletes Mentored", len(athletes_mentored))
    with col2:
        st.metric("Legend Connections", len(legend_connections))
    with col3:
        st.metric("Mentee Capacity", max_mentees)

    st.info("Mentorship connections coming in the next build.")

    with st.expander("✏️ Edit Mentorship"):
        edit_mentorship(user)

    st.markdown("---")

    # ── LOGOUT ────────────────────────────────────────────────────
    if st.button("Log Out"):
        logout()