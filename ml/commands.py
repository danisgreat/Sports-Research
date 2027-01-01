"""`python -m ml <command>` names and the module each one runs. Importing this loads nothing else."""
LEARN_COMMANDS = {"ingest": "ml.research_ingest", "features": "ml.features", "training": "ml.training_admission",
                  "cycle": "ml.cycle", "workflow": "ml.workflow",
                  "learning-status": "ml.learning_status", "registry": "ml.registry",
                  "prospective": "ml.evaluation.prospective", "calibration": "ml.calibration", "hedge-study": "ml.hedge",
                  "v3-backtest": "ml.evaluation.v3_backtest", "bkb-features": "ml.models.basketball_features",
                  "card-history": "ml.evaluation.card_history", "card-training": "ml.card_training", "capability": "ml.capability", "baseline": "ml.league_baseline",
                  "pregame": "ml.pregame", "reference": "ml.reference", "ledger": "ml.ledger", "card": "ml.picks",
                  "sim": "ml.sim.cli", "release-gate": "ml.releasegate", "backfill-basketball": "ml.backfill_basketball", "context-study": "ml.context_study", "league-day": "ml.league_day",
                  "settlement-view": "ml.evaluation.effective_settlement", "state": "ml.state", "source-audit": "ml.source_audit", "source-cycle": "ml.source_cycle", "source-ladder": "ml.source_ladder", "baseline-compare": "ml.baseline_compare", "audit-metrics": "ml.audit_metrics", "rank-v6": "ml.rank_v6",
                  "learning-log": "ml.learning_log",
                  "bulk-history": "ml.bulk_history", "external": "ml.external", "kit": "ml.kit.cli", "pooled": "ml.pooled",
                  "research-ops": "ml.research_operations", "one-chat": "ml.one_chat", "historical-pre-event": "ml.historical_pre_event", "deep-loss": "ml.deep_loss", "audit-controls": "ml.audit_controls", "team-strength": "ml.team_strength", "sim-check": "ml.sim.validate", "history-pack": "ml.history_pack"}
