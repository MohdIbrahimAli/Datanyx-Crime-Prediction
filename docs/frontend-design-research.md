# Frontend design resources and motion strategy for Datanyx

Research date: 29 November 2026. Scope: component libraries, animation engines, visual assets, inspiration sites, prompt-based design tools, and Claude/Codex-compatible design skills.

## Recommended direction

**For Datanyx, start with the existing React and Tailwind interface, add selected shadcn/ui primitives and Motion, and custom-design the map-to-incident experience.** Use React Bits, Aceternity, or Magic UI for a deliberately chosen visual moment. For a future presentation or storytelling page, consider GSAP and an optional Spline or Unicorn Studio scene.

The most useful interpretation of “Awwwards quality” is excellent art direction, typography, composition, responsive behavior, and carefully choreographed interactions. Adding effects to every card will not create that quality. The visual signature should come from this product: geography, news evidence, incident timelines, and the relationship between a source and its location.

This is a broad, curated directory, not a claim to enumerate every product on the web. Rankings and proposed uses below are project-specific judgments. Vendor capabilities are linked to primary sources. Published capabilities were researched; the tools were not all installed or benchmarked in this repository. Subscription prices and individual asset rights should be checked when selecting an actual purchase or download.

### Shortlist by job

| Job | First choice | Alternative | Why this choice for Datanyx |
|---|---|---|---|
| Functional controls | [shadcn/ui](https://ui.shadcn.com/docs) | [Base UI](https://base-ui.com/), [React Aria](https://react-spectrum.adobe.com/react-aria/) | Customizable controls for filters, dialogs, sheets, menus and navigation |
| React interface motion | [Motion](https://motion.dev/docs/react) | Native CSS for simple states | Fits state-driven list, panel and layout changes |
| Expressive ready-made effects | [React Bits](https://reactbits.dev/) | [Aceternity](https://ui.aceternity.com/), [Magic UI](https://magicui.design/) | Fast starting points for distinctive text, backgrounds and presentation components |
| Complex scroll choreography | [GSAP](https://gsap.com/) | [Anime.js](https://animejs.com/) | Suitable for a coordinated explanatory sequence |
| UI refinement skills | [Impeccable](https://impeccable.style/docs/) | [Anthropic frontend-design](https://raw.githubusercontent.com/anthropics/skills/main/skills/frontend-design/SKILL.md) | Helps establish and critique a coherent visual direction |
| Engineering and UX review | [Vercel agent skills](https://github.com/vercel-labs/agent-skills) | [Anthropic webapp-testing](https://raw.githubusercontent.com/anthropics/skills/main/skills/webapp-testing/SKILL.md) | Performance and interface review, followed by actual browser verification |
| Prompt-based component exploration | [v0](https://v0.app/docs) | [21st.dev](https://21st.dev/), [Figma Make](https://www.figma.com/make/) | Produce or discover a starting composition, then adapt it to our app |
| Real product UX references | [Mobbin](https://mobbin.com/) | [Lapa Ninja](https://www.lapa.ninja/) for page composition | Study filters, navigation, detail views and empty states |
| Creative implementation references | [Codrops](https://tympanus.net/codrops/category/tutorials/) | [GSAP showcases](https://gsap.com/showcase/) | Learn how specific effects are constructed |

## Fit with the current repository

The frontend manifest declares React, React Router, Vite, Tailwind, Leaflet/react-leaflet, Recharts and Lucide. It uses JavaScript/JSX conventions. These are the starting constraints, not a reason to migrate frameworks. See [frontend/package.json](../frontend/package.json), especially lines 12–24 and 26–38, and [conventions](conventions.md).

[ADR 0005](adr/0005-light-civic-ui.md) specifies a light civic interface, Inter, a blue accent, semantic status colors, and mobile readability. The current theme defines those tokens in [frontend/src/index.css](../frontend/src/index.css), beginning at line 5. A dramatic alternate brand direction would be a separate design decision; this research does not supersede the ADR.

Practical consequences:

- Prefer libraries with React support and source that can be adapted to the existing tokens.
- Specify JavaScript/JSX and Vite in every generation prompt. Review TypeScript, Next.js routing, server-component, image and font imports before copying examples.
- Preserve the API client and hook architecture described in [architecture](architecture.md). A beautiful component must not introduce a second data-fetching path.
- Preserve loading, empty and error states, source links, uncertainty labels and data-period explanations.
- Reuse existing shared components before adding another version of a button, chart or drawer.
- Treat a new marketing/storytelling route as a proposal. The current plan prioritizes the operational dashboard and trustworthy evidence.

## Component libraries and pluggable UI

Effort labels are qualitative estimates: **low** means styling or adapting a small component; **medium** means introducing behavior/dependencies and checking interactions; **high** means substantial custom work or architectural change. They are not measured implementation times.

### Controls and design system foundations

| Resource | What it supplies | Best use here | Integration and tradeoff |
|---|---|---|---|
| [shadcn/ui](https://ui.shadcn.com/docs) | Customizable component source, blocks and registry tooling | Filter bar, incident sheet, command menu, calendar, navigation | Low–medium. Source ownership helps customization; it also means maintaining copied code. Follow the [Vite guide](https://ui.shadcn.com/docs/installation/vite), adapting its setup to the existing project. |
| [Base UI](https://base-ui.com/) | Unstyled accessible React primitives | A bespoke control system with full visual freedom | Medium. Strong choice if we want to author the look ourselves. More styling work than a ready-made theme. |
| [Radix UI](https://www.radix-ui.com/) | Primitive components and a themed component offering | Dialogs, popovers, tooltips and menus | Medium. Distinguish Primitives from Themes when selecting a package. Avoid mixing equivalent control foundations without a reason. |
| [React Aria](https://react-spectrum.adobe.com/react-aria/) | Accessibility-oriented React components and hooks | Complex selection and input interactions | Medium. Useful when interaction requirements drive the design. Styling and integration still need deliberate work. |
| [Shadcnblocks](https://www.shadcnblocks.com/) | React/Tailwind blocks, application shells and templates | Starting compositions for an overview or information page | Low–medium. Catalog includes premium offerings. Adapt the visual system and domain content instead of importing an entire template. |
| [Cult UI](https://www.cult-ui.com/) | Animated components and blocks in the shadcn ecosystem | An unusual card, toolbar or explanatory visual | Medium. Its site identifies free, MIT-licensed components; separate linked products may have other terms. |

**Selection rule:** choose a primary control foundation. Do not install Base UI, Radix and React Aria simply because all appear in this directory. Match the dependency expected by the selected component and verify its keyboard and focus behavior after customization.

### Expressive and animated component collections

| Resource | Strongest role | Proposed Datanyx use | Caveat and commercial model |
|---|---|---|---|
| [React Bits](https://reactbits.dev/) | Creative text effects, animated backgrounds and interactive components | A restrained header reveal or abstract geographic treatment on a presentation surface | Source can be selected as JS/TS with CSS/Tailwind. Free library and separate Pro offering; inspect the selected source and terms. WebGL effects have a different cost from simple DOM effects. |
| [Aceternity UI](https://ui.aceternity.com/) | Highly expressive landing-page components, blocks and interactions | A process walkthrough, spotlighted explanation, or hero composition | React, Tailwind and Motion. Free/premium catalog distinctions matter. Many designs need simplification for a data-dense civic interface. |
| [Magic UI](https://magicui.design/) | Copyable animated components and decorative effects | Small product-story elements and an ingestion-to-map diagram | [Repository](https://github.com/magicuidesign/magicui) describes free open-source components. Check commercial extras separately. Keep animated backgrounds away from chart labels. |
| [Motion Primitives](https://github.com/ibelick/motion-primitives) | Smaller reusable animated interface patterns | Detail transitions and subtle disclosure behavior | Motion/Tailwind, MIT according to its repository. The README labels the project beta; review copied code before depending on it. |
| [Animate UI](https://animate-ui.com/) | Animated primitives for existing component foundations | Selected tabs, switches, dialogs or accordions | Current site supports Radix, Base UI and React Aria foundations. Avoid applying a blanket animation command to the entire application without inspecting the diff. |
| [21st.dev](https://21st.dev/) | A discovery catalog of components, themes, templates and copyable prompts | Find candidate layouts and adapt one coherent direction | Community source and prompts vary in dependencies, quality and license. A catalog is not a guarantee that all entries share a license or accessibility standard. |

**Best overall expressive starting point:** React Bits for browsing creative possibilities. **Best landing-page shortcut:** Aceternity. **Best restrained product-motion starting point:** Motion Primitives or a small custom Motion implementation. These are editorial choices, not benchmark results.

### Interaction utilities

| Resource | Use when | Why it is optional here |
|---|---|---|
| [TanStack Table](https://tanstack.com/table/latest) | Incident/evidence tables need controlled sorting, filtering and pagination | It supplies table behavior, not finished visual design. Keep a simple existing table if it meets the need. |
| [dnd kit](https://dndkit.com/) | Users genuinely need to reorder saved zones or configurable panels | Dragging needs a non-drag alternative and persisted behavior. Decorative drag interactions add little value. |
| [Embla Carousel](https://www.embla-carousel.com/) | A bounded media/story gallery is needed | Avoid carousels for urgent alerts or primary evidence. The homepage distinguishes stable and release-candidate documentation; select deliberately. |

## Animation engines and motion design

### Choose the engine by the interaction

| Tool | Best suited to | Fit and effort | Recommendation |
|---|---|---|---|
| Native CSS | Hover/focus states, short opacity/transform transitions, simple responsive behavior | Low; no additional animation runtime | Default for simple visual feedback. Respect [reduced-motion preferences](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion). |
| [Motion for React](https://motion.dev/docs/react) | State-driven enter/exit, layout changes, gestures and springs | Low–medium; React-native authoring model | Primary motion engine for the dashboard. Formerly Framer Motion; current docs use the `motion` package. |
| [GSAP](https://gsap.com/) | Coordinated timelines, scroll choreography, SVG and text sequences | Medium–high, depending on choreography | Add for a specific sequence that justifies it. The [current pricing page](https://gsap.com/pricing/) says the library is free, including formerly paid capabilities; do not repeat old Club GSAP pricing assumptions. Review its actual license for unusual redistribution cases. |
| [Anime.js](https://animejs.com/) | Timelines, SVG morphing/drawing, stagger and scroll-driven effects | Medium | A capable alternative for custom animation. Avoid adding it alongside GSAP for the same job. |
| [Lenis](https://lenis.dev/) | Smooth scrolling on an immersive story page | Medium; introduces scroll coordination work | Optional on a separate presentation surface. Keep normal scrolling in map, table and incident-list workflows. |
| [Rive](https://rive.app/) | Authored interactive graphics with runtime behavior | Medium–high; asset-authoring and runtime integration | Consider a purposeful explanatory illustration. Editor/export plans and runtime licensing are separate questions. |
| [LottieFiles](https://lottiefiles.com/) | Authored vector animations and animation assets | Low–medium for a finished asset | Useful for a small loading or onboarding illustration. Check each asset's terms and player cost; it is not automatically cheaper than CSS. |

Motion and GSAP may coexist if their responsibilities are explicit. For example, Motion can own a drawer while GSAP owns an isolated explanation scene. They should not both animate the same element's transform. React lifecycle cleanup, interrupted animations and route unmounts need testing.

### Proposed motion language

The following is a design proposal rather than measured timing guidance:

- **Feedback:** buttons, chips and selected controls should respond immediately and subtly.
- **Continuity:** make it clear which incident opened which detail panel; preserve context when the selection changes.
- **Attention:** highlight a user-selected location once. Continuous pulsing across the map competes with the evidence.
- **Explanation:** a news-to-deduplicated-incident diagram can reveal stages in order when the reader requests it.
- **Calm updates:** announce new data without reordering content underneath a user who is reading it.
- **Reduced motion:** replace spatial travel, parallax and decorative loops with immediate state changes or restrained fades. Motion has [dedicated accessibility guidance](https://motion.dev/docs/react-accessibility).

Avoid animated count-ups on crime statistics: intermediate numbers are visually prominent even though they do not represent observations. Avoid permanently moving text, forced introductory sequences, hover-only information, custom cursors in the dashboard, and scroll effects that delay access to controls.

## Custom graphics and immersive effects

| Resource | What it enables | Best surface | Cost and maintenance considerations |
|---|---|---|---|
| [Spline](https://spline.design/) | Browser-based interactive 3D authoring | A separate hero, explainer or presentation | Hosted tooling with plan-dependent export features. Test the actual exported scene on a phone and provide a static fallback. |
| [Unicorn Studio](https://www.unicorn.studio/) | Visual authoring of shaders, 3D and motion, plus embedding and MCP | An abstract background or branded hero | Check pricing, runtime delivery and export terms. Keep text and essential controls in accessible HTML. |
| [React Three Fiber](https://r3f.docs.pmnd.rs/getting-started/introduction) | Custom Three.js scenes authored in React | A bespoke visual that cannot be achieved cleanly with SVG/CSS | High effort: scene design, assets, GPU behavior and fallbacks. Its React compatibility is version-specific; follow the pairing documented for the selected release. |
| [Codrops tutorials](https://tympanus.net/codrops/category/tutorials/) | Concrete techniques for typography, shaders, transitions and creative layouts | Learning and prototyping signature effects | Tutorial code is a starting point. Inspect the linked repository license and replace demonstration imagery with licensed assets. |
| [Haikei](https://haikei.app/) | Generated SVG/PNG waves, grids and other abstract shapes | Static explanatory backgrounds | Often a simpler option than a shader runtime. Decorative shapes must not resemble actual risk measurements. |

A custom SVG outline and a carefully composed map can be more distinctive than a generic rotating globe. For Datanyx, real spatial context is a stronger visual idea than an unrelated 3D object. Abstract graphics should be visibly illustrative; do not manufacture incident dots for atmosphere.

## Maps and data visualization

| Resource | Role | Decision for this repository |
|---|---|---|
| Existing Leaflet/react-leaflet | Operational map and markers | Retain for the first polish pass. Improve selection, panel composition, legends and map/list coordination before changing engines. Its presence is verified in [package.json](../frontend/package.json), lines 15 and 19. |
| [MapLibre GL JS](https://maplibre.org/maplibre-gl-js/docs/) | A vector-map rendering alternative | Evaluate only if map styling or rendering requirements justify migration. Renderer licensing does not provide a tile service or remove attribution requirements. |
| [deck.gl](https://deck.gl/) | GPU-backed layered geospatial visualization | Consider when data volume or advanced layers actually require it. It supports React and multiple basemap integrations. A compelling visual demo is not evidence that this app needs GPU layers. |
| [Recharts](https://recharts.github.io/) | Composable React charts | Keep and refine chart typography, tooltips, ticks, legends and period labels. Already declared in [package.json](../frontend/package.json), line 22. |
| [visx](https://github.com/airbnb/visx) | Lower-level visualization components | A future option for a truly custom chart; expect to author more layout and interaction behavior. |

A polished map must communicate location precision, distinguish the selected item from severity, and offer a usable list alternative. A polished trend chart must keep missing data visible, label units and periods, and avoid drawing misleading continuity across series breaks. New rendering tools do not fix uncertain data.

## Assets and typography

| Resource | Useful for | Selection guidance |
|---|---|---|
| [Lucide](https://lucide.dev/) | Consistent interface icons | Already declared in the app. Standardize stroke, size and alignment before introducing another family. |
| [Phosphor Icons](https://phosphoricons.com/) | An alternate icon family | Consider only for a deliberate system-wide visual choice. Its interactive catalog needs browser inspection for exact variants. |
| [Google Fonts](https://fonts.google.com/) | Browsing font families | Explore only if the typography direction changes. Check the selected family's license and required language coverage. |
| [Fontshare](https://www.fontshare.com/) | Additional typeface discovery | The catalog and license page required JavaScript in this research environment. Verify the specific font terms directly before adoption. |
| [SVG Repo](https://www.svgrepo.com/) | Supplementary vectors and illustrations | Licensing varies across assets. Avoid mixing incompatible illustration styles or treating a site-wide “free” label as a specific license. |
| [LottieFiles](https://lottiefiles.com/) | Animated illustrations | Choose a small relevant asset; verify rights, recolor it to the system and stop unnecessary looping. |
| [Haikei](https://haikei.app/) | Customizable static SVG backgrounds | Good for lightweight supporting artwork when an animation adds no useful information. |

The accepted interface uses Inter. Better line length, weight hierarchy, numeral alignment, whitespace and responsive type sizing can improve it substantially without a font change. News screenshots and publisher photographs are not automatically licensed design assets; prefer source links and verified content over decorative news imagery.

## Inspiration and layout research sites

Use reference sites to extract a principle: hierarchy, alignment, transition continuity, density or interaction feedback. Build an original composition with the project's real content.

| Site | What to study | How to apply it |
|---|---|---|
| [Mobbin](https://mobbin.com/) | Shipped app and website screens | Study filters, search, detail views, navigation and empty states. Useful for operational UX. Full access may require a plan. |
| [Lapa Ninja](https://www.lapa.ninja/) | Landing pages organized by style and section | Compare composition and editorial rhythm; search relevant industry and layout categories. |
| [Curated](https://curated.design/) | Selected websites and reusable reference sections | Assemble a coherent reference board; distinguish free access from Pro filters. |
| [Codrops Creative Hub](https://tympanus.net/codrops/hub/tutorials/) | Working creative demos paired with tutorials | Identify an effect, inspect its implementation, then decide if it supports the product. |
| [Awwwards](https://www.awwwards.com/websites/) | Candidate reference for expressive web design | The catalog timed out during research. Browse manually before choosing current examples; no current winners or rankings are claimed here. |
| [Land-book](https://land-book.com/) | Candidate layout reference catalog | Automated access returned forbidden. Current catalog features and pricing remain unverified. |
| [Godly](https://godly.website/) | Historically circulated inspiration destination | The requested address redirected toward Recent Design, which could not be inspected. Treat old Godly recommendations as requiring re-verification. |

For a useful reference board, select an example of strong typography, an example of a clear map/detail layout, and an example of restrained interaction. Record what to borrow conceptually and what would be inappropriate for crime reporting. Screenshots alone do not reveal keyboard behavior, loading states or performance.

## Prompt based tools and visual builders

These products serve different workflows. A hosted website builder, a source-code generator and a component registry are not interchangeable.

| Tool | Output/workflow | Useful application here | Integration warning |
|---|---|---|---|
| [v0](https://v0.app/docs) | Prompting, screenshot inputs, code editing and component/application generation | Explore a map-and-detail layout or dashboard composition | Explicitly request Vite-compatible React JSX. Review any Next.js conventions, generated endpoints and fabricated sample data. |
| [21st.dev](https://21st.dev/) | Component discovery and prompts based on existing designs | Locate a candidate header, navigation or visual block | Inspect individual source, dependencies and license; normalize to our theme. |
| [Figma Make](https://www.figma.com/make/) | Prompt-to-code prototyping in the Figma ecosystem | Compare interaction directions visually before implementation | A prototype is not automatically connected to our API or ready for the repository. Validate the handoff. |
| [Subframe](https://www.subframe.com/) | Visual canvas and code-oriented React workflow | Design with existing components and tokens | Current site emphasizes React and existing codebases. Confirm platform support and the exact integration path on this Windows machine. |
| [Lovable](https://lovable.dev/) | Prompt-led application and website building | An isolated visual exploration | Avoid replacing the FastAPI architecture or merging a generated app wholesale. Review its data and backend assumptions. |
| [Bolt](https://bolt.new/) | Browser-based app/site generation and prototyping | A disposable interactive proof of concept | Extract selected UI work; verify dependencies and project structure before importing. |
| [Framer](https://www.framer.com/) | Visual website building and publishing | A standalone campaign or presentation site | Treat as a separate publishing platform. Do not assume portable application source suitable for our existing frontend. |
| [Webflow](https://webflow.com/) | Visual website authoring and hosting | A separately maintained editorial or marketing site | Export and hosted functionality depend on product capabilities and plans. This is not a reason to migrate the dashboard. |
| [Relume](https://www.relume.ai/) | Marketing-site generation from notes and existing material | Organize a public-facing product narrative | Current positioning emphasizes marketing sites; less relevant to specialized map interactions. |

**Recommended workflow:** collect references, specify the design system and data constraints, explore a single representative screen, then implement and validate in the actual repository. Subscribe to a tool only after its particular output or workflow proves useful. A plan price does not predict design quality.

## Claude and agent skills

A skill provides instructions and sometimes scripts; it is not a component dependency. An MCP server exposes tools or reference access; a registry distributes components. They can complement one another but solve different problems.

### Researched skill shortlist

| Skill or toolkit | Publisher | Purpose | Recommendation |
|---|---|---|---|
| [frontend-design](https://raw.githubusercontent.com/anthropics/skills/main/skills/frontend-design/SKILL.md) | Anthropic | Subject-specific art direction, typography and deliberate layout | Strong starting point for a new composition. Supply our civic theme and evidence requirements so aesthetic exploration remains appropriate. |
| [Impeccable](https://impeccable.style/docs/) | Community project | Design creation, critique, layout/type refinement, animation and polish commands | Strong choice for improving an existing interface through focused passes. Choose this or frontend-design as the primary visual-direction workflow. |
| [react-best-practices](https://github.com/vercel-labs/agent-skills) | Vercel | React/Next.js performance guidance | Apply React-relevant rules; do not import Next.js architecture into a Vite app merely to follow examples. |
| [web-design-guidelines](https://github.com/vercel-labs/agent-skills) | Vercel | Accessibility, focus, forms, motion, navigation and other UI reviews | Use after implementation, alongside actual browser checks. |
| [shadcn skill](https://ui.shadcn.com/docs/skills) | shadcn/ui | Component discovery, configuration-aware installation and composition | Add if shadcn is adopted. It reads project configuration, including aliases and the chosen primitive foundation. |
| [Motion AI Kit](https://motion.dev/ai-kit) | Motion | Motion skill, documentation access, MCP and performance tooling | Useful if Motion becomes the primary engine. Documentation search and best-practice portions are free; other capabilities require Motion+. |
| [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) | nextlevelbuilder community project | Structured design guidance and design-system exploration across stacks | Optional broad design reference. Its suggestions must not override ADRs or become arbitrary style mixing. |
| [webapp-testing](https://raw.githubusercontent.com/anthropics/skills/main/skills/webapp-testing/SKILL.md) | Anthropic | Playwright-based local application interaction and verification | Useful for screenshots, behavior checks and browser diagnostics; it is a testing workflow, not an art-direction tool. |
| [Animate UI skill](https://animate-ui.com/) | Animate UI | Guided animation integration for supported primitives | Optional if that library is selected. Avoid bulk conversion until a representative component has been reviewed. |

**Suggested sequence:** project guardrails → a primary design skill → the selected library's integration skill → UX/performance review → browser validation. Loading every overlapping design skill at once can produce competing instructions rather than a coherent direction.

Existing local skills remain relevant: [project-guardrails](../.claude/skills/project-guardrails/SKILL.md), [add-page](../.claude/skills/add-page/SKILL.md), and [handoff](../.claude/skills/handoff/SKILL.md). They handle repository obligations that external design skills do not know about.

### Installation references

The following are documented setup examples, not commands executed as part of this research. Review changes and prefer project-local installation where the installer supports it. Keep repository rules in force and inspect downloaded scripts before running them.

| Toolkit | Documented setup example | Source |
|---|---|---|
| Impeccable | `npx impeccable install` | [Installation documentation](https://impeccable.style/docs/) |
| shadcn skill | `pnpm dlx skills add shadcn/ui` | [Official skill page](https://ui.shadcn.com/docs/skills) |
| Motion AI Kit | `npx motion-ai` | [Official kit page](https://motion.dev/ai-kit) |
| UI UX Pro Max for Claude | `npx ui-ux-pro-max-cli init --ai claude` | [Repository setup](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) |

For Anthropic and Vercel skills, follow the selected repository's current setup instructions and install only the desired skills. Installer conventions and supported clients can change. UI UX Pro Max's current README explicitly distinguishes its current package from the older `uipro-cli` package; avoid blindly copying old installation posts.

### Proposed custom project skill

A future `datanyx-ui-craft` skill could make visual quality repeatable. This is a proposal, not an installed skill. Its instructions should require:

- Read the accepted theme, frontend conventions, current component inventory and data rules.
- Describe the primary user task and one visual direction before changing layout.
- Define a consistent type hierarchy, spacing system, density and motion behavior using existing tokens.
- Reuse controls; explain every new dependency and its purpose.
- Make source evidence, location precision and uncertainty easy to find.
- Implement loading, empty, error, selected, focus and reduced-motion states.
- Inspect the actual result on desktop and mobile, with keyboard navigation and realistic content lengths.
- Report observed checks and remaining issues; never substitute a polished mockup for working behavior.

## Recommended combinations

### Best fit for the existing dashboard

**Existing React/Tailwind + selective shadcn/ui + Motion + existing Leaflet/Recharts/Lucide + a custom visual system.**

Use this for the real application. Improve the main grid, persistent filters, incident list/detail relationship and source disclosure. Add a restrained expressive component only when it strengthens the explanation. Start with Impeccable or frontend-design, then use Vercel review guidance and browser verification.

Advantages: preserves the current architecture, makes the most important interactions feel intentional, and avoids platform migration. Main effort: bespoke composition and careful interaction testing.

### Fast expressive presentation

**React/Tailwind + Aceternity or React Bits + Motion + a static custom SVG treatment.**

Use for a proposed product story or demo introduction. Build around the real news-to-map workflow, retain an immediate way into the dashboard, and avoid unsupported prediction or coverage claims. Choose a primary component source so the result feels like a single design.

Advantages: fast access to expressive patterns. Main risk: recognizable template aesthetics if typography and composition are left untouched.

### Maximum custom motion

**Custom layout + GSAP + optional Lenis + one Spline, Unicorn Studio or React Three Fiber scene.**

Use only for a separately justified storytelling surface. Define static and reduced-motion versions first. Keep map gestures and operational controls outside the scroll choreography.

Advantages: the most control over distinctive sequences. Main costs: asset production, performance tuning, responsive choreography and maintenance. This combination is not the first implementation priority for Datanyx.

## Where to use the polish in Datanyx

| Surface | Proposed treatment | Candidate tool | What must remain clear |
|---|---|---|---|
| Overview | Strong editorial hierarchy with the map or evidence as the main visual | Tailwind, custom layout, Motion | Data periods, freshness and cited-versus-computed distinctions |
| Live Map | Stable split view, clear selection and a contextual incident sheet | Existing Leaflet + a dialog/sheet primitive + Motion | Location precision, source access and keyboard navigation |
| Incident detail | Well-spaced evidence, readable sources and progressive disclosure | Custom composition on accessible primitives | Reliability reasons and unknown fields |
| Trends | Consistent chart language and restrained updates | Existing Recharts | Missing periods, units and series breaks |
| Alerts | Clear hierarchy, stable ordering and explicit state feedback | CSS/Motion | Severity and reliability must not be conflated |
| Methodology | An optional step-by-step news-to-map explanation | SVG + Motion; GSAP only if needed | Actual pipeline behavior and known limitations |
| Model Lab | Legible comparisons and expandable explanations | Existing charts and accessible controls | Honest evaluation results without promotional animation |

These ideas support the plan's map, filters, reliability, comparison and trust requirements. They do not add unrelated product features.

## Reusable prompts

### Art direction and layout

```text
Review CLAUDE.md, docs/PLAN.md, docs/conventions.md, ADR 0005,
and the existing frontend components before proposing changes.

Design a refined civic intelligence interface for Datanyx. The primary task
is finding a reported incident on the map and inspecting its evidence.
Use our current light theme, semantic colors and typography. Build the
identity through composition, geography, whitespace and clear hierarchy.

Propose distinct layout directions and explain how each supports this task.
Identify the strongest direction and describe desktop and mobile behavior,
empty/error/loading states, keyboard interaction and reduced-motion behavior.
Reference specific components we already have. Label new dependencies.
Do not invent incidents, metrics, sources, location precision or live status.
Do not implement until the proposed direction is selected.
```

### Implement a selected screen

```text
Implement the selected design in the existing React + Vite + Tailwind app.
Use JavaScript/JSX and existing API client/hooks. Preserve routes and contracts.
Use our design tokens; reuse the shared components before adding dependencies.

Focus on the Live Map selection flow: map/list selection opens a clear detail
panel, preserves context, exposes source links and explains reliability.
Handle long text, missing fields, empty filters, loading and API errors.
Keep the interface usable at the mobile width required by our conventions.

Use Motion only where it explains a state change. Keep map gestures native.
Provide keyboard and reduced-motion behavior. Run lint/build and verify the
actual page in the browser. Report any behavior that remains unverified.
```

### Motion direction

```text
Review this screen's interactions and propose a consistent motion language.
For each animation specify its trigger, purpose, affected element, end state,
interruption behavior and reduced-motion alternative.

Prioritize selection continuity, disclosure and feedback. Do not animate crime
counts through invented intermediate values. Avoid continuous marker pulsing,
forced scrolling and independent entrance effects on every card. Use the
smallest suitable implementation: CSS first, Motion for state/layout changes,
GSAP only for a separately justified timeline.
```

### Prompt for a visual generation tool

```text
Create a UI exploration for a Telangana news-evidence map dashboard.
Target React JSX, Vite and Tailwind. Use light civic styling, readable type,
a blue accent and separately labeled reliability/severity states.

Show a desktop map/list/detail composition and a mobile adaptation.
Use explicitly labeled placeholder fields only in this exploration.
Do not invent crime statistics, sources, testimonials or prediction accuracy.
Include empty/loading/error views and keyboard focus states.
Return a component breakdown and dependency list. Do not create a backend,
authentication system, database or deployment configuration.
```

### Final design review

```text
Review the implemented UI for composition, typography, spacing, content density,
state clarity, keyboard access, mobile behavior, reduced motion and performance.
Check that charts, sources and uncertainty remain readable.

Use actual screenshots and interaction checks. Separate observed problems from
suggestions. Rank concrete fixes by user impact and cite their components.
Check slow loading, long titles, missing values and empty filter results.
Do not call the design production-ready solely because lint and build pass.
```

## Selection and verification checklist

Before adopting a resource, inspect the exact component or asset rather than only its homepage:

- **Ownership and terms:** identify the package/source license, asset license, attribution obligations and any paid export requirement.
- **Compatibility:** check peer dependencies against the lockfile, JSX/TSX differences, Tailwind generation, aliases and framework-specific imports.
- **Accessibility:** verify semantics, focus visibility, focus return, Escape behavior, touch controls and reduced motion after integration.
- **Performance:** compare the relevant route before and after; inspect JavaScript, image/font payloads, long tasks, layout shifts and GPU activity.
- **Behavior:** test unmounting, rapid selection changes, interrupted animations, resizing and missing data.
- **Data integrity:** no fabricated markers, animated pseudo-live activity or hidden uncertainty.
- **Maintainability:** record the source URL and version of copied code; keep changes understandable and avoid duplicate animation engines.

Use [Core Web Vitals](https://web.dev/articles/vitals) to understand loading, responsiveness and visual stability. Local performance runs are diagnostic; they do not establish field performance. A functioning animated demo is not proof of accessibility or reliable behavior in the production app.

## Practical next implementation

Begin with the Live Map and incident detail as a representative slice. Establish the layout, shared tokens and interaction states, then add motion and compare the result with the original. Reuse the resulting system across Overview, Alerts and Trends. Only after the operational experience is coherent should the team decide whether a more theatrical introduction serves the demo.

No library installation, subscription purchase, frontend redesign or new skill installation is included in this research change.
