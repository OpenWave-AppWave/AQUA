## What and why
<!-- One paragraph. Closes #... -->

## Agent behavior change
<!-- What will Claude do differently after this PR? Write "None" for docs, ci, chore, test. -->

## Evidence
<!-- Eval result before and after, or a transcript excerpt. Required when plugins/aqua/skills/ changes. -->

## Checklist
- [ ] Title follows Conventional Commits. It becomes the squash commit and the changelog entry.
- [ ] Breaking change is marked with `!` in the title and the migration is described above.
- [ ] `claude plugin validate . --strict` passes (marketplace).
- [ ] `claude plugin validate plugins/aqua --strict` passes (plugin).
- [ ] README.pl.md updated if README.md changed.
- [ ] Docs site updated, or "docs: no change".
