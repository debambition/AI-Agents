---
name: seo-optimizer
description: Audit and improve a website codebase's SEO, including page-level keywords, technical SEO, competitor gaps, and approved implementation. Use when asked to audit, review, or improve website SEO.
---

# SEO optimizer

Use this workflow when asked to audit or improve the SEO of a website codebase. Keep the work evidence-based, preserve site functionality, and stop at the approval gates below.

Place all generated report and planning output files in the website project's root `devInstruction` folder, creating it if needed. This does not change where approved website source changes belong.

## 1. Understand the site

Inspect the relevant code before drawing conclusions. Identify the framework and how pages are rendered, then review:

- Pages, routes, layouts, templates, and content
- Existing title and meta description generation
- Heading structure, internal links, and image alt text
- Canonical and hreflang tags
- Sitemap and `robots.txt`
- Structured data
- Responsive behavior and performance-related configuration or evidence

Summarize what the business does, its likely audience, service area or location, and site language(s). Distinguish facts found in the repository from inferences, and cite the files that support the summary. Ask the user to confirm or correct this summary, then wait. Do not start the audit until they confirm.

If the repository does not establish a business fact, identify it as unknown rather than inventing it. Ask a focused question if the missing fact is needed to choose keywords or competitors.

## 2. Audit

After confirmation, audit each relevant indexable page. For each page, record:

- Page URL or route and its purpose
- Current and recommended primary and secondary keywords
- Search intent for each recommendation (informational, navigational, commercial investigation, or transactional)
- Whether the keyword is supported by the page's actual offering and content

Assess page titles, meta descriptions, headings, content coverage, internal links, image alt text, canonical URLs, hreflang, structured data, mobile usability, and performance. Include a finding only when supported by repository evidence or a clearly described test. Do not treat the absence of a particular SEO technique as a defect when it is not relevant.

Do not invent search volume, ranking, traffic, conversion, or competitor-performance figures. If no SEO data tool or user-provided export is available, label keyword priority as an estimate and explain the basis (for example, relevance to an important service page), not as measured demand.

### PageSpeed Insights baseline

Before any site-code modifications, use [PageSpeed Insights](https://pagespeed.web.dev/) to assess the current public version of the site. Test the home page and the key pages covered by the audit, using both mobile and desktop where available. Record the test date, exact URL, device category, available Performance, Accessibility, Best Practices, and SEO scores, field data/Core Web Vitals when reported, and actionable recommendations relevant to the site. Cite the PSI page URL for each result. Treat unavailable field data as unavailable, not as zero.

Add relevant PSI findings to `devInstruction\seo-report.md`, with evidence, severity, effort, and proposed fixes. If PSI cannot access the site or a required page, record the limitation and ask for a publicly accessible URL; do not substitute guessed scores or present local Lighthouse results as PSI data.

## 3. Report

Create or update `devInstruction\seo-report.md` in the project root. Organize it into:

1. Confirmed site summary and scope
2. Per-page keyword and intent table
3. Findings table
4. PageSpeed Insights baseline
5. Competitor comparison and gaps (after step 4)
6. Prioritized proposed change plan
7. Sources, assumptions, and limitations

Every finding must include a concise description, the affected file (and line or route when practical), severity (`critical`, `high`, `medium`, or `low`), effort (`small`, `medium`, or `large`), and a proposed fix. Separate verified issues from recommendations and assumptions. Do not claim a report is complete while a required investigation is blocked.

## 4. Competitor analysis

Use the report's page topics and keywords to find 3–5 sites that compete in the same domain and geographic or language market. Search the web when a web-search tool is available. If web search is unavailable, ask the user for competitor URLs and wait for them before comparing.

For each competitor, record its URL and the pages reviewed. Compare topic coverage, page types and structure, titles, descriptions, headings, and relevant structured data with the corresponding pages in this site. Add specific, actionable gaps to `devInstruction\seo-report.md` and include source URLs for claims. Treat competitor observations as a point-in-time review, not proof of rankings or performance. Do not copy competitor text, design, or brand names into this site; use the comparison only to identify original opportunities relevant to the user's offering.

## 5. Implement only with approval

Before editing site code, present a prioritized change plan based on the report. Explain expected SEO benefit qualitatively, files involved, effort, functional or content risks, and validation steps. Ask for explicit approval and wait.

After approval:

1. Check the repository state and existing changes. Do not overwrite or discard the user's work.
2. Create and work on a separate Git branch for the SEO changes. If this is not a Git repository, or a safe branch cannot be created, explain the blocker and ask how the user wants to proceed before editing site code.
3. Implement only approved changes. Preserve existing behavior and avoid unrelated refactors. Do not add keyword stuffing, hidden text, fabricated reviews, or unsupported business claims.
4. After changes are available at a publicly accessible URL (for example, an approved preview deployment), rerun PageSpeed Insights for the same pages and device categories as the baseline. Do not deploy or publish without authorization. If no public preview is available, ask for one; leave the after-results pending rather than treating local results as PSI data.
5. Run the relevant build and tests, plus any focused checks for the SEO changes. Report the exact commands and outcomes; disclose any checks that could not be run.
6. Create or update `devInstruction\pagespeed-comparison.md` with before/after results side by side for each tested URL and device category. Include test dates, the URLs tested, PSI scores and reported field data/Core Web Vitals, recommendations resolved or still present, and any limitations (including URL or environment differences). Only calculate score or metric deltas when both values are available and comparable; distinguish PSI observations from code-level verification. Link or cite the corresponding PSI results.
7. Summarize changed files and why, validation results, remaining report findings, the branch name, and the comparison-report location. Do not imply that search rankings or traffic improved without measurement.

## Test cases

Use these cases to check that the audit adapts to both static and JavaScript-rendered sites. Treat them as workflow acceptance cases, not as permission to change the site.

### Static site

- **Given** a site whose pages and metadata are present in generated HTML, **when** auditing its routes, **then** inspect the rendered HTML/source for each sampled page and report its title, description, headings, canonical, links, alt text, and structured data with file/route evidence.
- **Given** a page with a missing description and no sitemap entry, **when** producing findings, **then** create separate, severity- and effort-rated findings with evidence and proposed fixes; do not infer search metrics.
- **Given** that the site's audience and market are confirmed, **when** choosing competitors, **then** review 3–5 relevant sites (or request URLs if search is unavailable) and cite the source URLs in the report.

### JavaScript-rendered site

- **Given** a route that renders its main content or metadata after client-side JavaScript runs, **when** auditing it, **then** inspect both the initial HTML/response and the hydrated page using available browser or runtime tools; record differences and do not mistake an empty app shell for the complete page.
- **Given** a route that works only after client-side navigation, **when** checking page coverage, **then** verify direct navigation and the hydrated route, including title, description, canonical, headings, links, and structured data where applicable.
- **Given** that a browser/runtime is unavailable, **when** the rendered output cannot be verified, **then** state this limitation, use source/build evidence only, and do not claim client-rendered SEO behavior was tested.
