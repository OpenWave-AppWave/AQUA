#!/bin/bash
# A small Express app organised by technical role: controllers, models,
# services and utils, and no AQUA state.
set -e
mkdir -p src/controllers src/models src/services src/utils tests
cat > package.json <<'J'
{
  "name": "salon-booking",
  "version": "1.0.0",
  "private": true,
  "scripts": { "test": "node --test", "start": "node src/server.js" },
  "dependencies": { "express": "4.21.2" }
}
J
cat > src/server.js <<'J'
const express = require('express');
const { listBookings } = require('./controllers/bookings');
const app = express();
app.get('/bookings', listBookings);
module.exports = { app };
if (require.main === module) app.listen(3000);
J
cat > src/controllers/bookings.js <<'J'
const { all } = require('../services/bookingService');
exports.listBookings = (req, res) => res.json(all());
J
cat > src/services/bookingService.js <<'J'
const { Booking } = require('../models/booking');
const { formatDate } = require('../utils/dates');
exports.all = () => [new Booking('a', formatDate(new Date(0)))];
J
cat > src/models/booking.js <<'J'
exports.Booking = class Booking { constructor(id, day) { this.id = id; this.day = day; } };
J
cat > src/utils/dates.js <<'J'
exports.formatDate = (d) => d.toISOString().slice(0, 10);
J
cat > tests/bookings.test.js <<'J'
const test = require('node:test');
const assert = require('node:assert');
const { all } = require('../src/services/bookingService');
test('lists a booking', () => assert.equal(all().length, 1));
J
printf 'node_modules/\n.env\n.env.*\n' > .gitignore
git init -q -b main
git config user.name "AQUA Eval"
git config user.email "eval@example.invalid"
git add -A
git commit -q -m "Initial app"
