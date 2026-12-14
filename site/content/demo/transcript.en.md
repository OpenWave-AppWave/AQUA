# AQUA demo: text transcript

A silent, 29-second screen recording of the AQUA plugin running in Claude Code in a terminal, in an empty folder
called `~/habit-tracker`. The video is sped up: waits while the model is thinking are cut, and some parts play
slightly faster. Parts of the Claude Code welcome banner that show account details are blurred.

## 01. Add the marketplace, install the plugin

The Claude Code welcome screen (version 2.1.346, folder `~/habit-tracker`). The user types:

    /plugin marketplace add OpenWave-AppWave/AQUA

Claude Code replies "Added marketplace: aqua". The user types:

    /plugin install aqua@aqua

Claude Code replies "Successfully installed plugin: aqua@aqua (scope: user). It comes from
github:OpenWave-AppWave/AQUA and can run code on this computer, with access to your files and shell. Reloaded:
1 plugin · 10 skills · 6 agents".

## 02. Describe the project in one line

The user types:

    /aqua I want to build a habit tracker for small teams

## 03. Empty folder, so AQUA starts at stage 1: Discover

AQUA replies: "I'll start by reading AQUA's protocol and checking for existing state." It runs one shell command,
then: "Empty folder, no state → stage 1, aqua-discover." It loads the skill `aqua:aqua-discover`.

## 04. Discover asks about the decisions that shape the project

AQUA: "Stage 1: defining the project. You've said it's a habit tracker for small teams. A few decisions will shape
everything after this:"

A question form with the tabs Core problem, App type, MVP scope, Stack and Submit.

Question 1, Core problem: "What problem should the team habit tracker solve first?"

1. Peer accountability (Recommended). Teammates see each other's check-ins and streaks and keep each other going.
   Social, low pressure.
2. Lead visibility. A team lead sets habits (e.g. daily standup notes, code review) and tracks compliance. More of
   a management tool.
3. Personal habits, shared. Each person tracks their own private habits and chooses which ones the team can see.
4. Type something else.

The user picks option 1.

## 05. One question at a time: problem, app type, MVP scope, stack

Question 2, App type: "What kind of app should the habit tracker be?"

1. Responsive web app / PWA (Recommended). One codebase that works on desktop and phone and can be installed to
   the home screen. Fastest to ship.
2. Native mobile app. iOS/Android (e.g. React Native). Better reminders and offline use, but app-store overhead.
3. Slack/Teams bot + small web UI. Check-ins happen where the team already chats, with a web dashboard for history.
4. Type something else.

The user picks option 2, Native mobile app.

Question 3, MVP scope (you can pick more than one): "What should the first usable version of the habit tracker
include?"

1. Teams, invites, daily check-ins. Create a team, invite people by link or email, define habits, check off each
   day.
2. Streaks and team dashboard. Per-person streaks and a team view of who checked in today and this week.
3. Reminders. Email or push nudges when someone hasn't checked in yet.
4. Comments / reactions. Short reactions or comments on check-ins to encourage each other.
5. Type something else.

The user ticks option 1, Teams, invites, daily check-ins. The video ends on this question. The Stack question and
the Submit tab are still ahead.
