# worksites (arc wks)

Worksites: the places work is done (a home workshop, a garage, a makerspace, a library), each with:
- **conditions**, set by hand on the page: ambient min / max, humidity, noise limit, mains;
- **machines**, with their readiness;
- **certifications / sign-offs** it issues;
- **policies** that restrict work beyond the long-term physical limits: a certification per machine class, material allow / block lists, supervision, PPE.

Plan: suite `AI-Notes/plans/WORKSITES_PLAN.md`.

**Rows:** Worksite, WorksiteCondition (one editable number each; `stated` false = unknown), WorksiteMachine, WorksiteCertification (its name is the sign-off id people hold in `AccessProfile.held_signoffs_json`), WorksitePolicy.

**Ownership, membership, people (wks-3):**
- Worksite and WorksiteMachine carry `ownership`: personal / household / private-membership / private-commercial / community / public, with an `owner_ref`.
- A private site needs standing: owner, a WorksiteMembership row, or a household role.
- Another person's personal machine needs its owner's permission (`shared_with_json`).
- Policies can target `ownership` in `applies_to_json`, and a `membership-required` policy names the roles that satisfy it.
- WorksiteMembershipTier holds the fee per period (`fee_stated` false = unknown, never 0), the access hours ("24/7" or weekly windows) and an hours cap.
- PersonAvailability holds a person's weekly windows and their weekly maximum, set by hand. People are AccessProfiles; their sign-offs are `held_signoffs_json`.

**Analyses:**
- `worksite-check`: can this profile do this work on this machine with this material here, and why not. It reads the mech `AccessProfile` / `ToolAccess` / `ManufacturingCapability` / `ManufacturingLimit` rows by name.
- `worksite-part-feasibility` (wks-2): mech's `mech-part-feasibility-for-profile` with each venue's own policies applied through its optional `site_policy` hook:
  - a site material rule excludes the machine;
  - a site certification the profile lacks becomes a sign-off step (`now` moves to `after-sign-offs`);
  - a rule that cannot be judged leaves the route undetermined;
  - supervision / PPE are carried as `site_conditions`.
  Mech imports nothing from worksites.
- `worksite-access`: standing, the hours a week the person can work there (their availability x the tier's hours x the site's open hours, capped) and the cost.
- `worksite-work-plan`: the check plus the weeks a job of N hours takes and the access cost over that time.
- `worksite-routing-check`: a making or assembly routing, step by step (each RoutingOperation's tool_refs).
- `worksite-set-availability`.
- `worksite-summary`.
- `worksite-set-condition`.

**Thermal:** a thermal schematic's environment may name a worksite. It is then solved at the site's stated ambient ends only.

**Page:** `/display/worksites`.

**Seeds:**
- Nova Labs, built from the shopprofiles fleet and its cited sign-offs.
- Dustin's workshop (SV08 and Voron 0.2 kits, in parts).
- A template library makerspace that allows PLA only (basis `example`).

Selftest: `cd modules && PYTHONPATH=..:. python3 worksites/worksites_selftest.py`.
