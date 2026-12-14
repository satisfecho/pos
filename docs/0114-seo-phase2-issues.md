# SEO Phase 2 - GitHub issues (post-deploy)

**Created:** 2026-12-05  
**Epic:** [#512](https://github.com/satisfecho/pos/issues/512)  
**Phase 1:** [#502](https://github.com/satisfecho/pos/issues/502) children #501-#507  

Do **not** reimplement prerender / registry / sitemap. Extend them. Do **not** claim ranking wins without GSC/Bing (or equivalent) evidence.

## Children (coder-sized)

| Issue | Priority | Slice |
|-------|----------|--------|
| [#513](https://github.com/satisfecho/pos/issues/513) | P0 | Production SEO acceptance gate after each deploy (www + apex; SHA; JS-off HTML; discovery assets; investigate stale external crawls) |
| [#514](https://github.com/satisfecho/pos/issues/514) | P1 | Localized titles / descriptions / H1 / OG / Twitter / lang for en|de|es - implemented on `development` |
| [#515](https://github.com/satisfecho/pos/issues/515) | P1 | Indexability + canonical hardening (noindex transactional; register/signup; host/slash; noindex staging) - implemented on `development` |
| [#516](https://github.com/satisfecho/pos/issues/516) | P1 | Exhaustive sitemap-driven regression suite + Core Web Vitals measurement notes - `npm run test:seo-sitemap` / `docs/0117-seo-core-web-vitals.md` |
| [#565](https://github.com/satisfecho/pos/issues/565) | P1 | Marketing home mobile LCP/CLS (lab Performance 56 on satisfecho.de, 2026-12-06; production remeasure 2026-12-13 in [0117](0117-seo-core-web-vitals.md)) |

## Suggested order for agents

1. **#513** first (P0 gate).  
2. **#515** then **#514**.  
3. **#516** last (asserts A-C behaviours).

Related docs: [0055-public-seo.md](0055-public-seo.md), [0110-seo-webmaster-submission-runbook.md](0110-seo-webmaster-submission-runbook.md), [seo-audit-baseline.md](seo-audit-baseline.md).

## #513 acceptance command

```bash
./scripts/seo-production-acceptance.sh
# Deploy CI: EXPECTED_COMMIT + EXPECTED_VERSION set from the shipped commit
# Optional tip-of-tree nested STRICT_404 (after #514/#515 live): SEO_RUN_PRERENDER_SMOKE=1
```

Wired in `.github/workflows/deploy-amvara9.yml` after the landing/API smoke step. Default gate is host checks only; tip registry smoke stays in `test:seo-js-off`.
