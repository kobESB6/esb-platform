// backend/utils/careerHistory.js
// Cleans a career history list before it is saved.
// Each row is one stop in someone's sports life: a school or team,
// a sport, a level, and the years they were there.
// Keeps only the fields we know, trims text, checks years, caps the list.

const MAX_ROWS = 30;
const MAX_TEXT = 100;
const CAREER_LEVELS = [
  'Youth', 'Middle School', 'High School', 'Club',
  'Junior College', 'College', 'Semi-Pro', 'Pro',
];

// Turn any value into trimmed text, no longer than MAX_TEXT.
function cleanText(v) {
  if (v === undefined || v === null) return '';
  return String(v).trim().slice(0, MAX_TEXT);
}

// A year is optional. If it is there, it must be a whole number
// from 1900 to next year.
function cleanYear(v, label, i) {
  if (v === undefined || v === null || v === '') return { year: null };
  const n = Number(v);
  const maxYear = new Date().getFullYear() + 1;
  if (!Number.isInteger(n) || n < 1900 || n > maxYear) {
    return { error: `Row ${i + 1}: ${label} must be a year from 1900 to ${maxYear}` };
  }
  return { year: n };
}

// Returns { rows } when the list is good, or { error } when it is not.
function cleanCareerHistory(list) {
  if (!Array.isArray(list)) return { error: 'careerHistory must be a list' };
  if (list.length > MAX_ROWS) {
    return { error: `careerHistory can have at most ${MAX_ROWS} rows` };
  }

  const rows = [];
  for (let i = 0; i < list.length; i++) {
    const r = list[i];
    if (r === null || typeof r !== 'object' || Array.isArray(r)) {
      return { error: `Row ${i + 1} is not a valid entry` };
    }

    const school = cleanText(r.school);
    const team   = cleanText(r.team);
    const sport  = cleanText(r.sport);
    const level  = cleanText(r.level);

    if (!school && !team) return { error: `Row ${i + 1}: add a school or a team` };
    if (!sport) return { error: `Row ${i + 1}: pick a sport` };
    if (level && !CAREER_LEVELS.includes(level)) {
      return { error: `Row ${i + 1}: unknown level "${level}"` };
    }

    const start = cleanYear(r.yearsStart, 'start year', i);
    if (start.error) return { error: start.error };
    const end = cleanYear(r.yearsEnd, 'end year', i);
    if (end.error) return { error: end.error };
    if (start.year && end.year && end.year < start.year) {
      return { error: `Row ${i + 1}: end year is before start year` };
    }

    // Build a brand-new row with only our six fields.
    // Anything extra the browser sent is dropped here.
    rows.push({
      school, team, sport, level,
      yearsStart: start.year,
      yearsEnd: end.year,
    });
  }
  return { rows };
}

module.exports = { cleanCareerHistory, CAREER_LEVELS };