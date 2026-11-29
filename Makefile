.PHONY: site test golden typecheck check install uninstall install-check
test:
	python3 -m unittest discover -s tests
golden:
	python3 tests/golden_cases.py
typecheck:
	pyright
check: test golden typecheck
install:
	python3 scripts/capability.py install
uninstall:
	python3 scripts/capability.py uninstall
install-check:
	python3 scripts/capability.py check
site:
	python3 scripts/build_site.py
