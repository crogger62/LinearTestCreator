# Test Plan Sub-Issue Creation Decision Table

This document describes the conditions required for the webhook handler to create a test plan sub-issue.

## Prerequisites

- Webhook event type: `Issue.update`
- Event action: `update`

## Decision Table

| Condition | Description | Required Value | Notes |
|-----------|-------------|----------------|-------|
| **C1: Event Type** | Type of webhook event | `Issue` | Must be an Issue event |
| **C2: Event Action** | Action performed on issue | `update` | Must be an update action |
| **C3: Current Delegate** | Current delegate ID of the issue | `== cursor_agent_id` | Issue must currently be delegated to Cursor |
| **C4: Previous Delegate** | Previous delegate ID (from `updatedFrom`) | `!= cursor_agent_id` OR `None` | Cursor was NOT previously delegated (this is a new delegation) |
| **C5: Parent Issue** | Whether issue has a parent | `parent_id is None` | Issue must NOT be a sub-issue itself |
| **C6: Not Test Plan/Test Case** | Issue title does not indicate it's already a test plan/test case | `True` | Issue title must NOT contain "test plan", "test case", or "implement test" (case-insensitive) |
| **C7: Existing Test Plan** | Test plan sub-issue already exists | `False` | No test plan sub-issue should already exist for this parent |

## Decision Logic

```
IF (C1 == "Issue" AND C2 == "update" AND C3 == True AND C4 == True AND C5 == True)
THEN
    Check C6 (not already a test plan/test case)
    IF (C6 == True)
    THEN
        Check C7 (existing test plan)
        IF (C7 == False)
        THEN
            Create test plan sub-issue with title "Test plan - [parent title]"
        ELSE
            Skip (test plan already exists)
        END IF
    ELSE
        Skip (issue is already a test plan or test case - prevents recursion)
    END IF
ELSE
    Ignore event
END IF
```

## Condition Details

### C1: Event Type
- **Source**: `event.get("type")`
- **Check**: Must equal `"Issue"`

### C2: Event Action
- **Source**: `event.get("action")`
- **Check**: Must equal `"update"`

### C3: Current Delegate
- **Source**: `data.get("delegateId")` or `data.get("delegate", {}).get("id")`
- **Fallback**: If not in `data`, fetch current issue state via API when `updatedFrom.delegateId` is present
- **Check**: `delegate_id == cursor_agent_id`
- **Purpose**: Ensures the issue is currently delegated to Cursor

### C4: Previous Delegate
- **Source**: `updatedFrom.get("delegateId")`
- **Check**: `previous_delegate_id != cursor_agent_id` OR `previous_delegate_id is None`
- **Purpose**: Ensures this is a NEW delegation to Cursor, not a re-delegation or update of an already-delegated issue

### C5: Parent Issue
- **Source**: `data.get("parentId")`
- **Check**: `parent_id is None`
- **Purpose**: Prevents creating test plans for sub-issues (only top-level issues get test plans)

### C6: Not Test Plan/Test Case
- **Source**: `data.get("title", "").lower()`
- **Check**: Issue title must NOT contain "test plan", "test case", or "implement test" (case-insensitive)
- **Purpose**: Prevents recursive test plan creation when a test plan sub-issue itself is delegated to Cursor
- **Examples**:
  - ✅ `"Implement feature X"` → Passes (no test-related keywords)
  - ❌ `"Test plan - LES-155 - Feature X"` → Fails (contains "test plan")
  - ❌ `"Implement test cases - LES-155"` → Fails (contains "implement test")
  - ❌ `"Test case for LES-155"` → Fails (contains "test case")

### C7: Existing Test Plan
- **Source**: Query sub-issues of parent: `client.get_sub_issues(parent_id)`
- **Check**: No existing sub-issue with title starting with "Test plan:" or containing "test plan" (case-insensitive)
- **Purpose**: Prevents duplicate test plan sub-issues

#### Sub-Issue Title Format:
- **Format**: `"Test plan - [parent title]"`
- **Example**: If parent issue title is "Add user authentication", the test plan sub-issue will be titled: `"Test plan - Add user authentication"`
- **Note**: The parent identifier (e.g., "LES-155") is NOT included in the title to keep it cleaner

#### Sub-Issue Content:
- The test plan sub-issue includes instructions for Cursor to:
  - Create a comprehensive test plan (documented in the issue description)
  - Implement actual TypeScript test files (unit and integration tests)
  - Create a single PR containing both the test plan documentation and all test script files
- Test scripts are created as `*.test.ts` or `*.spec.ts` files following TypeScript testing best practices

#### Detailed Logic Flow (C7):

1. **Query Sub-Issues**:
   - Executes GraphQL query: `issues(filter: { parent: { id: { eq: $parentId } } })`
   - Retrieves all sub-issues of the parent issue
   - Returns list of sub-issues with fields: `id`, `identifier`, `title`, `state.name`

2. **Iterate Through Sub-Issues**:
   - Loops through each sub-issue returned from the query
   - For each sub-issue, calls `_is_test_plan_issue(subissue)` to check if it's a test plan

3. **Test Plan Detection** (`_is_test_plan_issue` method):
   - Extracts the `title` field from the sub-issue
   - Checks two conditions (OR logic):
     - **Condition A**: Title starts with `"Test plan:"` (exact match, case-sensitive)
     - **Condition B**: Title contains `"test plan"` (anywhere in title, case-insensitive)
   - Returns `True` if either condition matches, `False` otherwise

4. **Decision**:
   - If any sub-issue matches the test plan criteria → **Skip creation** (return `{"status": "skipped", "reason": "Test plan sub-issue already exists"}`)
   - If no sub-issue matches → **Proceed with creation**

#### Example Titles That Match:
- ✅ `"Test plan: LES-155"` (starts with "Test plan:")
- ✅ `"Test plan - LES-155 - Provide enumeration"` (starts with "Test plan")
- ✅ `"Create test plan for LES-155"` (contains "test plan")
- ✅ `"TEST PLAN - LES-155"` (contains "test plan" - case-insensitive)
- ✅ `"Review: test plan needed"` (contains "test plan")

#### Example Titles That Don't Match:
- ❌ `"Implement test cases: LES-155"` (doesn't start with "Test plan:" and doesn't contain "test plan")
- ❌ `"Test cases for LES-155"` (contains "test" but not "test plan")
- ❌ `"Plan testing: LES-155"` (contains "plan" but not "test plan")

#### Important Notes:
- The check is performed **before** creating the sub-issue to prevent duplicates
- The check uses **title matching only** - it does not check issue type, labels, or other metadata
- The check is **idempotent** - if a test plan already exists, the webhook handler will skip creation and return a "skipped" status
- The GraphQL query uses `ID!` type for the `$parentId` variable in the filter

## Example Scenarios

### ✅ Scenario 1: Create Test Plan
- Event: `Issue.update`
- Current delegate: `cd759de8-6cf7-402e-a1c2-91442a167253` (Cursor)
- Previous delegate: `None` (was not delegated)
- Parent ID: `None` (top-level issue)
- Issue title: `"Add user authentication"` (does not contain test keywords)
- Existing test plan: `False`
- **Result**: ✅ Create test plan sub-issue with title "Test plan - Add user authentication"

### ❌ Scenario 2: Already Delegated
- Event: `Issue.update`
- Current delegate: `cd759de8-6cf7-402e-a1c2-91442a167253` (Cursor)
- Previous delegate: `cd759de8-6cf7-402e-a1c2-91442a167253` (Cursor - already was Cursor)
- Parent ID: `None`
- **Result**: ❌ Ignore (C4 fails - was already delegated to Cursor)

### ❌ Scenario 3: Sub-Issue
- Event: `Issue.update`
- Current delegate: `cd759de8-6cf7-402e-a1c2-91442a167253` (Cursor)
- Previous delegate: `None`
- Parent ID: `95ba6b47-80e2-48fc-bee4-9c005138d443` (has parent)
- **Result**: ❌ Ignore (C5 fails - is a sub-issue)

### ❌ Scenario 4: Not Delegated to Cursor
- Event: `Issue.update`
- Current delegate: `None` or different user ID
- Previous delegate: `None`
- Parent ID: `None`
- **Result**: ❌ Ignore (C3 fails - not delegated to Cursor)

### ❌ Scenario 5: Issue Already a Test Plan/Test Case (Prevents Recursion)
- Event: `Issue.update`
- Current delegate: `cd759de8-6cf7-402e-a1c2-91442a167253` (Cursor)
- Previous delegate: `None`
- Parent ID: `None`
- Issue title: `"Test plan - LES-155 - Feature X"` (contains "test plan")
- **Result**: ❌ Skip (C6 fails - issue is already a test plan, prevents recursive creation)

### ❌ Scenario 6: Test Plan Already Exists
- Event: `Issue.update`
- Current delegate: `cd759de8-6cf7-402e-a1c2-91442a167253` (Cursor)
- Previous delegate: `None`
- Parent ID: `None`
- Issue title: `"Add user authentication"` (does not contain test keywords)
- Existing test plan: `True` (found sub-issue "Test plan - Add user authentication")
- **Result**: ❌ Skip (C7 fails - test plan already exists)

## Flow Diagram

```
Webhook Received
    │
    ├─ Event Type == "Issue" AND Action == "update"?
    │   ├─ NO → Ignore event
    │   └─ YES → Continue
    │
    ├─ Current delegate == Cursor agent ID?
    │   ├─ NO → Ignore event
    │   └─ YES → Continue
    │
    ├─ Previous delegate != Cursor agent ID?
    │   ├─ NO → Ignore event (was already delegated)
    │   └─ YES → Continue
    │
    ├─ Parent ID == None? (not a sub-issue)
    │   ├─ NO → Ignore event (is a sub-issue)
    │   └─ YES → Continue
    │
    ├─ Issue title contains "test plan", "test case", or "implement test"?
    │   ├─ YES → Skip (prevents recursion)
    │   └─ NO → Continue
    │
    ├─ Check for existing test plan sub-issue
    │   ├─ EXISTS → Skip (return "skipped")
    │   └─ NOT EXISTS → Create test plan sub-issue with title "Test plan - [parent title]"
    │
    └─ Return success/error
```

## Implementation Notes

- The delegate check (C3) may require fetching the current issue state via API if `delegateId` is not present in the webhook `data` object but is present in `updatedFrom`
- The recursive prevention check (C6) examines the issue title to prevent test plan sub-issues from triggering another test plan creation
- The existing test plan check (C7) queries all sub-issues of the parent and checks their titles
- All conditions must be met simultaneously (AND logic) for the test plan to be created
- The test plan sub-issue title format is: `"Test plan - [parent title]"` (parent identifier is NOT included)
- PR naming instructions are included in the issue description template to guide Cursor on naming pull requests: `"Test Plan - [parent title]"`

## Related: Test Script Creation

Test script creation is now handled within the test plan sub-issue itself. The test plan template includes instructions for Cursor to create both:
- Test plan documentation (in the issue description)
- Actual TypeScript test files (unit and integration tests in `*.test.ts` or `*.spec.ts` format)

Both are delivered in a single PR. The separate test case sub-issue creation flow (Scenario 2) is currently disabled but the code is preserved for future use.

See [Test Case Creation Decision Table](./test_case_creation_decision_table.md) for details on the disabled test case sub-issue creation flow (Scenario 2).
