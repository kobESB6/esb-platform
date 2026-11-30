// utils/email.js — ONE email check for all three signups.
// Simple on purpose: something@something.something, no spaces, not too long.
// The real proof an email works is the reset link landing in the inbox.
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

// Returns an error message if the email looks wrong, or null if it's fine.
function emailProblem(email) {
  if (typeof email !== 'string' || email.trim().length === 0) {
    return 'Email is required';
  }
  const clean = email.trim();
  if (clean.length > 254 || !EMAIL_PATTERN.test(clean)) {
    return 'Please enter a real email address, like name@example.com';
  }
  return null;
}

module.exports = { emailProblem };