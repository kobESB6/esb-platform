// models/User.js
// ONE model for all three roles (athlete, coach, legend).
// Hybrid design: matchable fields = real columns, full profile bodies = JSONB.

const { DataTypes } = require('sequelize');
const sequelize = require('../config/database');

const User = sequelize.define('User', {
  // ─── IDENTITY (flat columns, present on every user) ───
  id: {
    type: DataTypes.UUID,
    defaultValue: DataTypes.UUIDV4,  // Sequelize generates the UUID for us
    primaryKey: true,
  },
  name:  { type: DataTypes.STRING, allowNull: false },
  email: { type: DataTypes.STRING, allowNull: false, unique: true },
  password: { type: DataTypes.STRING, allowNull: false },  // bcrypt hash
  resetToken:       { type: DataTypes.STRING, allowNull: true },   // bcrypt hash of reset token; null when no reset pending
  resetTokenExpiry: { type: DataTypes.DATE,   allowNull: true },   // token dead after this timestamp; null when none pending
  role: {
    type: DataTypes.ENUM('athlete', 'coach', 'legend'),
    allowNull: false,
  },
  tier:       { type: DataTypes.STRING, defaultValue: 'basic' },
  isVerified: { type: DataTypes.BOOLEAN, defaultValue: false },
  profilePhoto: { type: DataTypes.STRING, allowNull: true },

  // ─── PROMOTED MATCHABLE FIELDS (copied up from IDMM for fast search) ───
  primarySport:   { type: DataTypes.STRING, allowNull: true },
  sportsPlayed:   { type: DataTypes.ARRAY(DataTypes.STRING), defaultValue: [] },
  position:       { type: DataTypes.STRING, allowNull: true },
  school:         { type: DataTypes.STRING, allowNull: true },
  graduationYear: { type: DataTypes.INTEGER, allowNull: true },
  gpa:            { type: DataTypes.DECIMAL(3, 2), allowNull: true },
  heightInches:   { type: DataTypes.INTEGER, allowNull: true },   // total inches (5'7" = 67) — sortable/searchable
  weightLbs:      { type: DataTypes.INTEGER, allowNull: true },   // pounds — sortable/searchable
        coachType:      { type: DataTypes.STRING, allowNull: true },   // ← add here: 'highschool' | 'college', null for non-coaches
  athleteType: {
    type: DataTypes.STRING,
    allowNull: true,   // null for coaches, legends, and athletes made before this change
    validate: {        // youth is NOT allowed yet: parent accounts aren't built
      isIn: [['highschool', 'college']],
    },
  },
  recruitingStatus: {
    type: DataTypes.STRING,
    allowNull: true,   // null for coaches and legends
    validate: {        // only these five values can be saved
      isIn: [['Uncommitted', 'Receiving Interest', 'Offered', 'Verbally Committed', 'Signed']],
    },
  },

  // ─── IDMM BODIES (JSONB — the flexible, evolving profile) ───
  onTheField:     { type: DataTypes.JSONB, defaultValue: {} },
  inTheClassroom: { type: DataTypes.JSONB, defaultValue: {} },
  offTheField:    { type: DataTypes.JSONB, defaultValue: {} },

  // ─── OTHER FLEXIBLE BLOBS ───
  recruiting:     { type: DataTypes.JSONB, defaultValue: {} },   // coach recruiting activity
  mentorship:     { type: DataTypes.JSONB, defaultValue: {} },   // legend↔athlete mentorship
  linkedProfiles: { type: DataTypes.JSONB, defaultValue: [] },
  progression:    { type: DataTypes.JSONB, defaultValue: {} },
// ─── COACH PREFERENCES (empty for athletes/legends; filled for coaches) ───
  wishlist:       { type: DataTypes.JSONB, defaultValue: {} },

  
}, {
  tableName: 'users',
  timestamps: true,   // auto-manages createdAt + updatedAt
  indexes: [
    { fields: ['role'] },           // fast "get all coaches"
    { fields: ['primarySport'] },   // fast sport filtering
    { fields: ['graduationYear'] }, // fast recruiting-class filtering
    { fields: ['sportsPlayed'], using: 'gin' },   // ← multi-sport search
    { fields: ['coachType'] },   // fast "get all college coaches"
    { fields: ['athleteType'] },   // fast "get all high school athletes" (youth never searchable)
    { fields: ['heightInches'] },   // recruiting: filter by height
    { fields: ['weightLbs'] },      // recruiting: filter by weight
    { fields: ['recruitingStatus'] }, // recruiting: filter by commitment
  ],
});

module.exports = User;