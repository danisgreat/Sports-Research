# Final soccer source pass

The [status table](status.csv) covers eight soccer scopes. The [admission table](admission.csv) records URL checks for the local v30.1 preseason schedule and [The Away End](https://theawayend.co/sikkim-premier-division-league/). Wikipedia contributors supplied the preseason records under CC BY-SA.

The private matches.csv contains 361 club friendlies, four explicitly labelled Coupang Play Series results and 61 dated SFA A Division S-League scores. Repeated fixture identities and same-day side conflicts were filtered. Sikkim entries use the SFA competition table, excluding the separate Sikkim Premier League. The scorer field is preserved verbatim in private reported_scorers.csv. It is unsuitable as a player identity key. The standard team feature calculation produced 852 rows. Published friendly scores do not establish 90-minute duration or venue advantage. Keep these distinct from verified regulation settlement.

The separate [archival events](events.csv) file lists eight historical card finals across five other scopes, with their original line numbers. These retain historical competition labels, including tentative reserve league labels. They provide no independent contemporary verification, training eligibility or prospective evidence.

Run build.py from this directory with repository dependencies installed. It reads the local preseason archive, checks source access and uses the sibling gated capture module to obtain the Sikkim table. The private folder is ~/sports_private_data/audit_20261216/gaps/football3. The probes.py diagnostic tests access to alternative sources. Only the approved Sikkim results enter the new web-derived table.
