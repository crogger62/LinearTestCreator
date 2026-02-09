Linear - Auto test plan and test script generation

## Quick Start: What Users Need to Do

| Approach | Setup Required | Per-Issue Action |
|----------|---------------|------------------|
| **MVP (Recommended)** | None | Add instruction to issue description OR configure once in agent settings |
| **Full Automation** | Webhook infrastructure + API integration | Just assign issue to Cursor agent |

**Recommendation:** Start with MVP to validate Cursor's capabilities before investing in automation infrastructure.

---

## Recommended MVP Approach (Start Here)

**Simpler Alternative:** Before building complex automation, test if Cursor can follow instructions directly:

### User Actions Required (MVP)

**Option A - Issue Description:**
1. Create an issue in Linear (or use an existing issue)
2. Add to the issue description:
   ```
   Cursor, ensure that you develop a comprehensive testing plan when working on this issue.
   ```
3. Assign the issue to the Cursor agent
4. That's it! Cursor should generate both the implementation code AND the test plan/cases

**Option B - Agent Settings (One-time setup):**
1. Navigate to Linear's agent settings for Cursor
2. Add to the agent's default guidance/instructions:
   ```
   Always develop a comprehensive testing plan when working on issues.
   ```
3. Going forward, any issue assigned to Cursor will automatically include test plan generation
4. No need to add instructions to each individual issue

**Why start here:**
- Validates that Cursor can understand and execute test plan generation instructions
- No infrastructure required - just test the agent's capabilities
- If this works well, may reduce need for complex automation
- Quick validation before investing in webhook/API automation

**Success Criteria for MVP:**
- Cursor generates a test plan (where? in PR description? in issue comments? in code comments?)
- Cursor writes test cases alongside implementation code
- Quality and comprehensiveness of test plans/cases meets requirements

**Next Steps:**
1. Test Option A with a few sample issues
2. Evaluate output quality and format
3. If successful, consider Option B for team-wide defaults
4. Only proceed to full automation flow if MVP doesn't meet needs

---

## Full Automation Flow (Future Enhancement)

### User Actions Required (Full Automation)

**One-time Setup (Admin/DevOps):**
1. Set up webhook endpoint to receive Linear webhook events
2. Configure webhook in Linear (Settings > Administration > API)
   - Subscribe to `Issue.updated` events
   - Point to your webhook handler URL
3. Implement webhook handler that:
   - Detects when assignee changes to Cursor agent
   - Creates test plan sub-issue via GraphQL API (includes instructions for both test plan and test scripts)
4. Store Cursor agent's user ID for detection logic
5. Configure status names (e.g., which status = "Done")

**Note:** Test script creation is handled via prompting in the test plan sub-issue template. The webhook creates a single sub-issue that instructs Cursor to create both the test plan and test scripts (unit & integration tests) in one pass.

**Per-Issue Actions (End User):**
1. Create an issue in Linear
2. Assign the issue to the Cursor agent
3. That's it! The automation handles the rest:
   - Webhook detects assignment → checks if issue is already a test plan/test case (prevents recursion) → creates test plan sub-issue with title "Test plan - [parent title]"
   - Cursor generates test plan AND test scripts (unit & integration tests) → updates sub-issue description with test plan → creates TypeScript test files
   - Cursor opens a single PR containing both the test plan documentation and all test script files

**Note:** The test plan sub-issue now includes both test plan creation and test script implementation. Test scripts (unit and integration tests) are created as actual TypeScript files (`*.test.ts` or `*.spec.ts`) in the same PR as the test plan.

---

This is Notion AI's response to my request to evaluate the following flow:

Flow:
User creates an issue in Linear and assigns it to an AI agent (thinking Cursor but others would work). This dispatches the AI agent to write the code to implement the issue resulting in a PR.
Automation: a webhook detects an issue has been delegated to Cursor (is this possible?). It then adds a subissue to the original issue to write the test plan using the AI agent. (where does it get written?). 
Automation: After the test plan is written in the prior step (status=done), the system checks if the parent issue has the "BuildTestCase" label. If the label is present, another issue is created to write the test cases using the test plan as input and the resulting test case is submitted as a PR. 
At the end of this flow, an issue delegated to the AI agent would have 1) code to implement the issue, 2) a test plan to test the issue and 3)  test cases written to test the implemented feature. 


Notion AI Response: 

1. Base assumption: assigning issues to agents like Cursor
This part is already aligned with the current direction:
Linear supports "agents as assignees" that can read context, touch your repo, and open PRs (e.g. Codegen, Cursor, etc.).[1][2]
The mental model "assign issue to agent, agent drafts PR, Linear tracks status" is explicitly in current GTM and product narrative.[3][2]
So: "Issue → assigned to Cursor-like agent → PR opened" is viable today, assuming:
Cursor (or your agent of choice) is integrated as a Linear agent user.
You have the GitHub integration wired so PRs sync back.

2. "Webhook detects issue has been delegated to Cursor" — is that possible?
You can get close, but it's not a one-click native automation:
Today, Linear does not have a general-purpose built‑in automation engine that lets you say "when assignee = X, then do Y" entirely in‑product.[4]


The pattern for similar flows (e.g. auto‑creating QA sub‑issues on status change) is:

 "Use API + webhooks or Zapier/Tines/n8n to build this externally."[5][4][6]


Concretely, to detect assignment to Cursor:
Subscribe to the issues webhook in Linear.
In your webhook handler, look for:
assigneeId changing to the Cursor agent's user ID, and/or
a specific label/status that means "delegated to Cursor".
So: Yes, "webhook detects delegated to Cursor" is viable, but via custom automation (API or low‑code tool), not a native rule UI.

3. "Automation adds a sub‑issue to write the test plan" — where does the test plan live?
Once your webhook detects "delegated to Cursor", your automation can:
Create a sub‑issue via GraphQL API with:
Parent: the original issue ID.
Assignee: test‑planning agent (could be same Cursor agent or another agent).
Template: "Write test plan for [ISSUE KEY]".
Where to store the test plan (today‑viable options):
In the sub‑issue description as rich text (cleanest, keeps everything in Linear).
In comments on that sub‑issue (if you want more conversational history).
In an external doc system (GitHub markdown file, Notion doc, etc.) and link back – but that's extra routing work.
Given today's feature set and how customers are encouraged to keep agent work visible in the issue context,[1][7] the most viable pattern is:
Sub‑issue "Test plan: [parent issue]" with the full plan in the description.
Your "test plan writer" agent would then:
Read the parent issue + relevant context.
Generate the plan.
Update the sub‑issue description via API.

4. "After test plan done → check BuildTestCase label → create issue for test cases → PR"
Again, this is technically doable with custom automation:
Triggering on "test plan done":
Linear has issue webhooks, so your external service can watch for:
Status of the "Test plan" sub‑issue moving into your Done/"Approved" column.
This is the same pattern as "when QA sub‑issue goes to Approved, trigger X", which we already steer customers to handle via API/Zapier.[5][4][6]
Creating the test‑case issue:
Your service checks if the parent issue has the "BuildTestCase" label. If present, it creates a new sub‑issue "Test Case - [parent title]".
It can:
Include the test plan (copied or linked) in the description.
Assign to a test‑implementation agent (could be Cursor again).
Attach labels like automation:test-cases.
Agent → PR for tests:
From there, the agent runs very similarly to the coding agent:
Reads the test‑case issue + plan.
Generates test code locally.
Opens a GitHub PR (or adds commits to existing PR, depending on how you design it).
Links PR back to the test‑case issue so Linear can sync status.[1][2]
So: "Test plan done → auto‑create 'test cases' issue → agent writes tests → PR" is viable via API/agent integration. There's nothing in today's feature set that blocks it, but nothing that wires it up automatically out of the box either.

5. End‑state: "Issue delegated to AI has code, test plan, test cases"
From Linear's perspective you'd end up with:
Parent issue:
Linked implementation PR (from code‑gen agent).
Two sub‑issues:
"Test plan - [ISSUE TITLE]" (Done, description = plan).
"Test Case - [ISSUE TITLE]" (Done, linked test PR).
Optionally:
Labels or custom fields indicating "agent‑completed", "tests‑generated", etc.
GitHub links on both sub‑issues and parent.
This is conceptually very aligned with how Linear is positioning itself as the orchestration layer between humans and agents across SDLC.[7][2][8]
The gap is simply that:
There is no general "workflow builder" UI in Linear yet to model this whole multi‑step flow end‑to‑end.[9][4]
You rely on:
Agents integration (Cursor or others) to actually generate code/PRs/tests.
Linear APIs + webhooks (or Zapier/Tines/n8n) to stitch together:
"Assignee changed to agent" → create test‑plan sub‑issue.
"Test‑plan issue moved to Done" → create test‑case issue.
Optional: status/PR sync behaviors beyond the built‑in GitHub integration.

6. Quick viability verdict
Conceptual viability: Strong. This is exactly in line with "agents as teammates in Linear" and is already used in pitches and materials.[3][7][2]
Native, no‑code viability: Not today. You'd need external automation; Linear intentionally does not have a full global automation engine yet.[4]
Practical path today:
Use Linear for Agents + Cursor (or similar) for code + PR creation.
Use webhooks + API or Zapier/Tines/n8n to:
Detect assignment to a given agent.
Auto‑create sub‑issues.
Trigger downstream issues when statuses change.
Store test plan / test cases as issue descriptions (plus linked PRs).
If it's helpful, I can outline this as a concrete technical design (which webhooks, example GraphQL mutations, and how you'd pass context to Cursor) tailored to how your teams are already using agents.
