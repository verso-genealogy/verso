- `verso folds-migrate` runs the old `generate_config_names.py.legacy` through the config loader's new
  `verso.core.pipeline.config.run_config`, which `load_config` uses too. The codemod no longer keeps a loader
  of its own, and no longer sets a module's `__file__` by hand.
