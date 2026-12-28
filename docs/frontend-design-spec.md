# APS490 Pre-branch frontend design specification

**Proposed for review · Baseline `a5c308b` · Desktop-first web**

Keep the Service Assistant identity and the existing journey. Use a white canvas, restrained typography and clear actions to help visitors find a service channel and prepare for a simulated visit. Implementation requires approval.

## Evidence and limits

### Desktop measurements supplied by the team

The team measured TD Canada’s public Personal Banking, Contact Us and appointment pages at **1348 CSS px**. These are the team's reported observations. This review did not independently inspect live computed styles. The measurements establish no mobile behavior, breakpoint, hover style or usage rights.

| Observed role                             | Colour                          |
| ----------------------------------------- | ------------------------------- |
| Background                                | `#FFFFFF`                       |
| Primary interaction, heading, link        | `#008A00`, `#1A5336`, `#038203` |
| Body text                                 | `#1C1C1C`                       |
| Pale accents                              | `#F9FCF4`, `#F6FAF0`            |
| Supporting surface                        | `#F9F9F9`                       |
| Light input border, medium control border | `#DADADA`, `#8C8C8C`            |

| Observed text   | Size / approximate line height, px |
| --------------- | ---------------------------------- |
| Main heading    | 26 / 34                            |
| Section heading | 22 / 31                            |
| Subheading      | 18 / 28                            |
| Body            | 15 / 23–24                         |
| Button          | 16 / 22–24                         |

### Asset access and licensing

The research identifies custom Graphik and Display fonts and a proprietary icon font. Redistribution rights and access to licensed files are unconfirmed. Public visibility grants no assumed permission. Use local system fonts and installed Lucide icons only. Do not download, trace, embed or hotlink TD assets, copy markup or stylesheets, reproduce official layouts, or introduce logos, illustrations or external requests.

## Proposed prototype system

Keep Tailwind’s existing `@theme inline` and global CSS variables. Replace the green-tinted `#F5F8F6` canvas, scattered colour literals and decorative surfaces. Retain the current dark notice with white text. Use semantic roles across components.

| Token or role          | Proposed value       | Use                                               |
| ---------------------- | -------------------- | ------------------------------------------------- |
| canvas, card, field    | `#FFFFFF`            | Page, transcript, panels and controls             |
| ink, muted             | `#1C1C1C`, `#525252` | Body, help and source text                        |
| heading, link          | `#1A5336`, `#038203` | Headings and underlined links                     |
| primary, primary-hover | `#008A00`, `#007A00` | Opaque primary fill with white type               |
| surface                | `#F9F9F9`            | Customer messages and neutral grouping            |
| highlight, selected    | `#F9FCF4`, `#F6FAF0` | Preparation summary and checked choice            |
| line, input-line       | `#DADADA`, `#8C8C8C` | Dividers and essential control edges respectively |
| focus, error           | `#1A5336`, `#B42318` | Focus ring and validation text                    |
| notice                 | `#123B2A`            | Existing university disclosure                    |

- Keep Arial, Helvetica, sans-serif. Use rem equivalents of the observed heading scale with medium weight. Use 15/24 body, 16/24 inputs and actions, 15/22 labels and 13/20 supporting text. Let long labels wrap. Avoid compressed uppercase captions and promotional display text.
- Use 8 px between related elements, 12 px inside compact controls, 16 px within cards, 24 px between groups and 32 px between major sections. Preserve responsive shell sizing. Use 0–4 px corners on controls and cards, up to 12 px on message bubbles. Remove decorative gradients and shadows. Keep functional focus rings and dialog backdrop.
- Use single-colour outline icons, 16–20 px inline and 24–32 px for service categories. Prefer green on white. Limit thin circular enclosures to category icons. Hide decorative icons from assistive technology and name icon-only actions. Avoid sparkles and robot imagery.

All 13 exports below were verified against installed `lucide-react` 0.468.0.

| Meaning                                | Export                                               |
| -------------------------------------- | ---------------------------------------------------- |
| Branch, ATM, online, phone             | Landmark, Banknote, Monitor or Smartphone, Phone     |
| Appointment, documents, card, location | CalendarDays, FileText, CreditCard, MapPin           |
| Help, navigation, security             | CircleHelp, ChevronRight or ChevronDown, ShieldCheck |

### Interaction and accessibility

Use a minimum 44 px target for buttons, suggestions, slots and fields. Replace 32 px pill suggestions and 36–40 px compact buttons. Keep primary actions solid, secondary actions white with green text and border. Keep text labels visible when space permits.

| State          | Required cue                                                                                                             |
| -------------- | ------------------------------------------------------------------------------------------------------------------------ |
| Hover          | Darken primary fill or tint an outlined action and strengthen its border                                                 |
| Keyboard focus | 2 px visible ring with offset and a contrasting gap on solid controls. Preserve composer focus-within and reduced motion |
| Selected       | Check mark or explicit selected text plus a stronger border and native or accessible selection state                     |
| Disabled       | Neutral fill, legible muted label and disabled semantics                                                                 |
| Loading        | Retain pending label, status announcement and duplicate-submit protection                                                |
| Error          | Show specific text beside the relevant control or in the existing alert. Preserve retry and entered values               |

Calculated solid-colour contrast against white is approximately 4.53:1 for primary green, 5.00:1 for link green and 3.36:1 for the field border. Keep primary fills opaque. Use the darker link colour for small text on white. Reserve the light divider for nonessential edges. Check rendered combinations at 4.5:1 for normal text and 3:1 for essential boundaries and focus indicators. Check keyboard operation without relying on colour.

## Implementation plan by file

Paths below are relative to `frontend/src/`. Apply each group separately after approval. Keep component interfaces, handlers, accessible names and existing test assertions stable.

### 1. Shared foundation

| File                                    | Proposed change                                                                                                                                        |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `app/globals.css`                       | Set tokens and type scale. Refine chips, fields, focus and loading colours. Keep shell grids, transcript overflow, textarea growth and reduced motion. |
| `components/ui/button.tsx`              | Adjust existing variants, target sizes, corners and focus states. Check icon and small variants for overflow.                                          |
| `components/ui/card.tsx`                | Reduce shared corner radius and use a neutral outline.                                                                                                 |
| `components/ui/dialog.tsx`              | Soften decorative shadow and align surfaces. Preserve Radix focus trapping, dismissal and focus return.                                                |
| `components/layout/PrototypeNotice.tsx` | Check contrast and wrapping. Keep simulation and non-affiliation text intact.                                                                          |
| `components/layout/AppHeader.tsx`       | Align title, help and reset actions. Preserve conditional New conversation and How it works.                                                           |

### 2. Welcome and conversation

| File                                  | Proposed change                                                                                                                             |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `components/chat/WelcomeScreen.tsx`   | Keep the centred 58rem maximum width, composer, privacy reminder and question order. Refine heading and spacing.                            |
| `components/chat/SuggestedTasks.tsx`  | Keep two desktop columns and narrow stacking. Use bordered white question cards with consistent icons. Check compact mode separately.       |
| `components/chat/MessageComposer.tsx` | Align both composer variants, input border, placeholder, send button and disabled feedback. Preserve keyboard submission and height limits. |
| `components/chat/ChatWorkspace.tsx`   | Restyle transcript frame, follow-ups, retry and panel trigger. Preserve the active layout, reset, focus and conditional panel.              |
| `components/chat/MessageList.tsx`     | Adjust whitespace and pending indicator only. Retain live log, keyboard scrolling and 48 px follow threshold.                               |
| `components/chat/ChatMessage.tsx`     | Use visible speaker labels, white assistant entries and neutral customer bubbles with distinct alignment.                                   |
| `components/chat/GuidanceCard.tsx`    | Align channel heading, icon, numbered steps, document checks and readable sample source. Keep all four channels.                            |

Keep the existing 58rem conversation maximum and 84rem expanded workspace. Do not restore the unused JourneyOverview, add history, marketing navigation or login, or change script selection.

For a preparation card attached to a booking confirmation, show the branch icon, “Simulated branch visit” and “Branch appointment”. Keep the task checklist and mock source. Earlier messages retain their original channel recommendation.

### 3. Shared appointment UI

Coordinate the three file diffs with the appointment owner. Keep the desktop right column at 1024 px and above under default browser settings. Retain the narrow dialog sheet below it. Verify the CSS 64rem breakpoint and JavaScript 1023px query together.

| File                                              | Proposed change                                                                                                                                            |
| ------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `components/appointments/AppointmentPanel.tsx`    | Refine title, separators, alert and footer. Preserve independently scrolling body, external form association, close behavior and focus return.             |
| `components/appointments/AppointmentForm.tsx`     | Align labels, selects, date and three-column slot grid. Make selected, unavailable and invalid states explicit. Preserve existing controls and validation. |
| `components/appointments/BookingConfirmation.tsx` | Replace local colour literals, clarify simulated reference, summary and preparation details. Preserve return to chat.                                      |

Do not edit hooks, fixtures, reducer, types, API scripts, backend, RAG or knowledge base. Keep temporary React state, Toronto dates, availability, prefill, validation, retained choices and single simulated confirmation event. No personal data collection, persistence, real transactions or external booking links. No new dependencies. Follow existing JSDoc, camelCase, named constant, ESLint and Prettier rules.

## Future presentation boundary

Plan for optional content within the existing message, guidance and action areas. Leave current props and demo contracts unchanged. No placeholder data, new API client or Python calls.

- A message can eventually contain one or two answer sections. Let long text wrap. Allow answers without channel cards, clarification choices, unsupported explanations, warnings and separate security guidance.
- Keep source information separate from steps. Future citations may need title, source URL, version and review date. Distinguish simulated procedures from public education. Definitions cannot prompt booking.
- Reserve action space for a future `booking_suggestion` with its label, purpose and source IDs. Preserve the demo’s current automatic panel opening. A suggestion cannot confirm a booking.
- Defer reconciliation of `taskId` and `resolved_task`, short and catalogue task IDs, `checklist` and `preparation_checklist`, and `openBooking`, draft `open_booking` and RAG `suggest_booking` to an approved integration phase.

See [web architecture](architecture.md), [RAG architecture](rag-architecture.md), [demo guide](demo-guide.md) and [handoff roadmap](../PROJECT_TASK_ROADMAP.md).

## Approval and validation

Before application edits, obtain design approval and capture baseline screenshots. Repeat the same journeys after implementation with matching viewport heights and fixture choices.

| Width in CSS px | Welcome                     | Conversation             | Booking open                         |
| --------------- | --------------------------- | ------------------------ | ------------------------------------ |
| 1440            | Centred grid                | Readable line length     | Right panel and footer               |
| 1280            | Grid and composer alignment | Follow-up wrapping       | Independent scroll areas             |
| 1024            | No clipping                 | Narrowest desktop chat   | Side-by-side controls and footer fit |
| 390             | Stacked questions           | Reachable send and reset | Sheet, focus trap and dismissal      |

At every width check overflow, keyboard focus, readable sources and disclosures. Exercise loading, retry, unsupported input, reset, long transcripts, slot selection, validation, confirmation and reopening. Verify that scrolling up preserves the reading position. Retain every existing behavioral assertion. Change selectors only if a visual change requires it and explain why.

From `frontend/`, run lint, formatting, typecheck, production build and then Playwright in sequence. Use the README browser override if necessary. Never rebuild during the test run.

```sh
npm run lint
node_modules/.bin/prettier --check src tests
npm run typecheck
npm run build
npm run test:e2e
git diff --check
```

Report files, visual changes, results, failures, screenshot pairs and unresolved decisions. Leave changes uncommitted for review.
