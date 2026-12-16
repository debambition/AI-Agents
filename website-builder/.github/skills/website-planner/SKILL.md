---
name: website-planner
description: Plan a new website or redesign before design or code work. Elicit goals and audiences, research keywords, define content and sitemap, and produce an approval-ready website brief.
---

# Website planner

Use this workflow when the user wants to plan a new website or redesign an existing one. This skill produces planning documents only: do not create designs, mockups, or website code. A numbered task/action outline in `devInstruction\website-design.mg` is a plan for future work, not authorization to start that work.

Ask questions in small batches of a few related questions, then use the answers to decide what remains unclear. Avoid overwhelming the user with a long questionnaire. Do not ask for information they have already provided or that can be verified from supplied materials.

## 1. Goal and audience

Learn enough about the business and project to propose a useful website. Ask about:

- Business, offer, location or service area, and language(s)
- Competitors or examples the user considers relevant
- Existing website, brand assets, copy, photography, product data, and other material
- Whether this is a new site or a redesign, including known issues or constraints

Identify and document:

- The primary website goal and main visitor action (for example: buy, book, get in touch, or another action)
- Any secondary visitor action
- One to three audience groups, each with needs, questions, and likely objections
- How success will be measured, using measurable outcomes or events where the user can define them

If facts or measures are unknown, label them as open questions or proposed measures; do not make up business facts, targets, or baseline performance. Present a short summary of the goal, offer, audiences, and success measures. Ask the user to confirm or correct it and wait before continuing.

## 2. Keyword research

After the user confirms the summary, identify keyword themes for each audience need and group them by search intent (informational, navigational, commercial investigation, or transactional). Use web search when available to validate phrasing and discover relevant topics. Cite sources for externally researched observations.

Do not invent search volumes, rankings, or traffic estimates. If no SEO tool or user-provided data export is available, mark keyword priority as an estimate and explain its qualitative basis, such as relevance to the primary goal or closeness to the main visitor action. If web search is unavailable, state that limitation and proceed using the user's language and known offer, marking keyword ideas as unvalidated.

## 3. Content and structure

Propose the smallest useful set of pages for the confirmed goals and audiences. For every page, specify:

- Page name and proposed URL or route
- Purpose and primary audience
- Main keyword or topic and search intent
- Primary call to action, plus a secondary call to action when appropriate
- Key sections, in a logical order
- Proposed SEO title and meta description
- Required text and image assets

Label each required text or image item as `supplied`, `to be drafted`, or `missing`, based on materials the user has actually provided. Identify who or what can supply missing items when known. Use explicit placeholders such as `[price to confirm]`, `[service area to confirm]`, or `[customer image needed]`; never invent testimonials, prices, certifications, outcomes, product details, or other claims.

Include a Mermaid sitemap that represents the proposed pages and their parent-child or navigation relationships. Keep it consistent with the page list. For a redesign, distinguish existing pages to retain, revise, combine, or remove when the available evidence supports those recommendations; mark uncertain decisions for confirmation.

## 4. Output and approval

Place all generated output files in the website project's root `devInstruction` folder, creating it if needed. Write `devInstruction\website-brief.md` and `devInstruction\website-design.mg` there.

The `devInstruction\website-brief.md` must include:

1. Project context and confirmed summary
2. Primary and secondary goals, visitor actions, audiences, and success measures
3. Keyword themes grouped by audience need and search intent, with priority basis and sources or limitations
4. Page list with purpose, audience, keyword, and call to action
5. Mermaid sitemap
6. Page-by-page section outlines, SEO titles, and meta descriptions
7. Text and image inventory with `supplied`, `to be drafted`, or `missing` status
8. Open questions, assumptions, and decisions requiring confirmation

The `devInstruction\website-design.mg` file is a plain-text/Markdown-style task and action outline derived from the brief. Use sequential task numbers (`Task 1`, `Task 2`, ...) and hierarchical action numbers scoped to their task (`Action 1.1`, `Action 1.2`, `Action 2.1`, ...). Each task should state its intended outcome; each action should be a concrete, verifiable step that contributes to that outcome. Keep task and action numbering unique, sequential, and consistent with the brief. Include dependencies or prerequisites when known and identify open decisions as blockers rather than assuming answers. Do not represent planned work as completed.

After writing both files, summarize their locations, key decisions, task/action outline, and open questions, then ask the user to review and approve the brief and plan. Stop there. Do not start design, content drafting, prototyping, or implementation as part of this skill.

## Test cases

Use these scenarios to check that the planning process adapts to different business types. They are workflow acceptance cases, not permission to invent missing facts or proceed to design.

### Local service business with little material

- **Given** a local service business with an offer and service area but little existing copy or photography, **when** gathering requirements, **then** ask focused questions about its service, location, audience, differentiators, and main contact action, a few at a time.
- **Given** the user has not supplied customer stories, prices, credentials, or photos, **when** outlining pages, **then** mark these as `missing` or use clear confirmation placeholders rather than fabricating them.
- **Given** the business has a confirmed location and goal, **when** proposing structure, **then** include only useful pages for its audiences, a consistent Mermaid sitemap, page-level calls to action, and qualitative keyword priorities if SEO data is unavailable.
- **Given** the brief is ready, **when** exporting the plan, **then** write `devInstruction\website-design.mg` with sequential task numbers and correctly scoped hierarchical action numbers, and stop for approval without executing them.

### Online shop with many products

- **Given** a shop with many products and product data, **when** planning its structure, **then** ask how products are categorized and which shopping actions matter, and propose category and product page patterns instead of an unmanageably long page list.
- **Given** product details vary or are incomplete, **when** defining page content and SEO metadata, **then** identify reusable fields and mark missing product claims, prices, images, or descriptions for confirmation rather than inventing them.
- **Given** the shop serves multiple audiences or product needs, **when** researching keywords, **then** group topics by audience need and intent, state when priorities are estimates, and connect recommended page types to clear purchase or support calls to action.
- **Given** the brief includes reusable category and product page patterns, **when** exporting the plan, **then** number tasks and their actions consistently in `devInstruction\website-design.mg`, representing planned future work without expanding the file into a product-by-product implementation.
