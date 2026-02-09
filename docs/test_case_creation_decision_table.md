# Test Case Sub-Issue Creation Decision Table

**⚠️ STATUS: DISABLED** - The entry point for this flow (Scenario 2) is currently disabled. Test script creation is now handled within the test plan sub-issue itself via prompting. This document is preserved for reference and potential future use.

This document describes the conditions required for the webhook handler to create a test case sub-issue (when enabled).

## Prerequisites

- Webhook event type: `Issue.update`
- Event action: `update`

## Decision Table

| Condition | Description | Required Value | Notes |
|-----------|-------------|----------------|-------|
| **C1: Event Type** | Type of webhook event | `Issue` | Must be an Issue event |
| **C2: Event Action** | Action performed on issue | `update` | Must be an update action |
| **C3: Has Parent** | Whether issue has a parent | `parent_id is not None` | Issue must be a sub-issue |
| **C4: Status Changed to Done** | Current status name | `== done_status_name` | Status must be "Done" (or configured done status) |
| **C5: Previous Status Not Done** | Previous status name | `!= done_status_name` | Status was NOT previously "Done" (this is a status change TO Done) |
| **C6: Is Test Plan Issue** | Issue title matches test plan pattern | `True` | Issue title must start with "Test plan:" or contain "test plan" |
| **C7: Parent Has BuildTestCase Label** | Parent issue has BuildTestCase label | `True` | Parent issue must have label "BuildTestCase" |
| **C8: Existing Test Case** | Test case sub-issue already exists | `False` | No test case sub-issue should already exist for this parent |

## Decision Logic

```
IF (C1 == "Issue" AND C2 == "update" AND C3 == True AND C4 == True AND C5 == True)
THEN
    Check C6 (is test plan issue)
    IF (C6 == True)
    THEN
        Fetch parent issue
        Check C7 (parent has BuildTestCase label)
        IF (C7 == True)
        THEN
            Check C8 (existing test case)
            IF (C8 == False)
            THEN
                Create test case sub-issue
            ELSE
                Skip (test case already exists)
            END IF
        ELSE
            Skip (parent missing BuildTestCase label)
        END IF
    ELSE
        Ignore event (not a test plan issue)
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

### C3: Has Parent
- **Source**: `data.get("parentId")`
- **Check**: `parent_id is not None`
- **Purpose**: Only sub-issues can trigger test case creation (when they complete)

### C4: Status Changed to Done
- **Source**: `data.get("state", {}).get("name")`
- **Check**: `status_name == done_status_name` (default: "Done")
- **Purpose**: Test case creation is triggered when test plan is completed

### C5: Previous Status Not Done
- **Source**: `updatedFrom.get("state", {}).get("name")`
- **Check**: `previous_status_name != done_status_name`
- **Purpose**: Ensures this is a transition TO Done, not an update while already Done

### C6: Is Test Plan Issue
- **Source**: Issue fetched via `client.get_issue(issue_id)`
- **Check**: `_is_test_plan_issue(issue)` returns `True`
- **Purpose**: Only create test cases when a test plan sub-issue is completed

#### Detailed Logic Flow (C6):

1. **Fetch Issue**:
   - Executes GraphQL query: `issue(id: $id)` to get full issue details
   - Retrieves issue with fields: `id`, `identifier`, `title`, `description`, `state`, etc.

2. **Test Plan Detection** (`_is_test_plan_issue` method):
   - Extracts the `title` field from the issue
   - Checks two conditions (OR logic):
     - **Condition A**: Title starts with `"Test plan:"` (exact match, case-sensitive)
     - **Condition B**: Title contains `"test plan"` (anywhere in title, case-insensitive)
   - Returns `True` if either condition matches, `False` otherwise

3. **Decision**:
   - If issue is a test plan → **Continue to C7** (check BuildTestCase label)
   - If issue is NOT a test plan → **Ignore event** (not a test plan completion)

#### Example Titles That Match (C6):
- ✅ `"Test plan: LES-155"` (starts with "Test plan:")
- ✅ `"Test plan - LES-155 - Add user authentication"` (starts with "Test plan")
- ✅ `"Create test plan for LES-155"` (contains "test plan")
- ✅ `"TEST PLAN - LES-155"` (contains "test plan" - case-insensitive)
- ✅ `"Review: test plan needed"` (contains "test plan")

#### Example Titles That Don't Match (C6):
- ❌ `"Implement test cases: LES-155"` (doesn't start with "Test plan:" and doesn't contain "test plan")
- ❌ `"Test cases for LES-155"` (contains "test" but not "test plan")
- ❌ `"Plan testing: LES-155"` (contains "plan" but not "test plan")
- ❌ `"Add user authentication"` (no test-related keywords)

### C7: Parent Has BuildTestCase Label
- **Source**: Parent issue fetched via `client.get_issue(parent_id)`
- **Check**: `_has_build_test_case_label(parent_issue)` returns `True`
- **Purpose**: Only create test cases for parent issues explicitly labeled with "BuildTestCase"
- **Label Format**: Exact match, case-sensitive: `"BuildTestCase"`

#### Detailed Logic Flow (C7):

1. **Fetch Parent Issue**:
   - Executes GraphQL query: `issue(id: $parent_id)` to get full parent issue details
   - Retrieves parent issue with fields including `labels.nodes[]` array

2. **Label Extraction** (`_has_build_test_case_label` method):
   - Extracts `labels` object from parent issue
   - Accesses `labels.nodes[]` array (GraphQL connection structure)
   - Handles case where `labels` might be empty or missing

3. **Label Iteration**:
   - Iterates through each label in `labels.nodes[]`
   - For each label, extracts `name` field
   - Compares `label.name == "BuildTestCase"` (exact match, case-sensitive)

4. **Boolean Check**:
   - Uses explicit boolean comparison: `if has_label is True:` to ensure accurate detection
   - Prevents false positives from truthy values (e.g., empty strings, None, etc.)

5. **Logging**:
   - Logs the full labels structure for debugging
   - Logs each label name being checked
   - Logs the final result and type: `has_label={has_label} (type: {type(has_label).__name__})`

6. **Decision**:
   - If BuildTestCase label found → **Continue to C8** (check for existing test case)
   - If BuildTestCase label NOT found → **Skip** (log: "Parent issue does not have BuildTestCase label - skipping test case creation")

#### Example Label Structures:

**Valid Label Structure:**
```json
{
  "labels": {
    "nodes": [
      {"id": "abc-123", "name": "BuildTestCase"},
      {"id": "def-456", "name": "Feature"}
    ]
  }
}
```
Result: ✅ `has_label = True` (BuildTestCase found)

**Missing Label:**
```json
{
  "labels": {
    "nodes": [
      {"id": "def-456", "name": "Feature"}
    ]
  }
}
```
Result: ❌ `has_label = False` (BuildTestCase not found)

**Empty Labels:**
```json
{
  "labels": {
    "nodes": []
  }
}
```
Result: ❌ `has_label = False` (no labels)

**Case Sensitivity:**
- ✅ `"BuildTestCase"` → Matches
- ❌ `"buildtestcase"` → Does NOT match (case-sensitive)
- ❌ `"Build Test Case"` → Does NOT match (spaces matter)
- ❌ `"buildTestCase"` → Does NOT match (case-sensitive)

### C8: Existing Test Case
- **Source**: Query sub-issues of parent: `client.get_sub_issues(parent_id)`
- **Check**: No existing sub-issue with title containing "test case" or "implement test" (case-insensitive)
- **Purpose**: Prevents duplicate test case sub-issues

#### Sub-Issue Title Format:
- **Format**: `"Test Case - [parent title]"`
- **Example**: If parent issue title is "Add user authentication", the test case sub-issue will be titled: `"Test Case - Add user authentication"`
- **Note**: The parent identifier (e.g., "LES-155") is NOT included in the title to keep it cleaner

#### Detailed Logic Flow (C8):

1. **Query Sub-Issues**:
   - Executes GraphQL query: `issues(filter: { parent: { id: { eq: $parentId } } })`
   - Retrieves all sub-issues of the parent issue
   - Returns list of sub-issues with fields: `id`, `identifier`, `title`, `state.name`

2. **Iterate Through Sub-Issues**:
   - Loops through each sub-issue returned from the query
   - For each sub-issue, extracts the `title` field and converts to lowercase

3. **Test Case Detection**:
   - Checks if title contains "test case" OR "implement test" (case-insensitive)
   - Uses substring matching: `"test case" in title.lower()` OR `"implement test" in title.lower()`

4. **Decision**:
   - If any sub-issue matches the test case criteria → **Skip creation** (return `{"status": "skipped", "reason": "Test case sub-issue already exists"}`)
   - If no sub-issue matches → **Proceed with creation**

#### Example Titles That Match (C8):
- ✅ `"Test Case - Add user authentication"` (contains "test case")
- ✅ `"Implement test cases - LES-155"` (contains "implement test")
- ✅ `"TEST CASE - Feature X"` (contains "test case" - case-insensitive)
- ✅ `"Create test case for LES-155"` (contains "test case")
- ✅ `"Implement test: LES-155"` (contains "implement test")

#### Example Titles That Don't Match (C8):
- ❌ `"Test plan - LES-155"` (contains "test" but not "test case" or "implement test")
- ❌ `"Add user authentication"` (no test-related keywords)
- ❌ `"Plan testing: LES-155"` (contains "test" but not "test case")

## Example Scenarios

### ✅ Scenario 1: Create Test Case
- Event: `Issue.update`
- Has parent: `True` (parent_id = "95ba6b47-...")
- Current status: `"Done"`
- Previous status: `"In Progress"` (not Done)
- Is test plan: `True` (title: "Test plan - Add user authentication")
- Parent has BuildTestCase: `True` (label found)
- Existing test case: `False`
- **Result**: ✅ Create test case sub-issue with title "Test Case - Add user authentication"

### ❌ Scenario 2: Missing BuildTestCase Label
- Event: `Issue.update`
- Has parent: `True`
- Current status: `"Done"`
- Previous status: `"In Progress"`
- Is test plan: `True`
- Parent has BuildTestCase: `False` (label not found)
- **Result**: ❌ Skip (C7 fails - parent missing BuildTestCase label)

### ❌ Scenario 3: Not a Test Plan Issue
- Event: `Issue.update`
- Has parent: `True`
- Current status: `"Done"`
- Previous status: `"In Progress"`
- Is test plan: `False` (title: "Implement feature X")
- **Result**: ❌ Ignore (C6 fails - not a test plan issue)

### ❌ Scenario 4: Status Not Changed to Done
- Event: `Issue.update`
- Has parent: `True`
- Current status: `"In Progress"`
- Previous status: `"Todo"`
- **Result**: ❌ Ignore (C4 fails - status not Done)

### ❌ Scenario 5: Already Was Done
- Event: `Issue.update`
- Has parent: `True`
- Current status: `"Done"`
- Previous status: `"Done"` (was already Done)
- **Result**: ❌ Ignore (C5 fails - was already Done, not a transition)

### ❌ Scenario 6: Not a Sub-Issue
- Event: `Issue.update`
- Has parent: `False` (parent_id is None)
- **Result**: ❌ Ignore (C3 fails - not a sub-issue)

### ❌ Scenario 7: Test Case Already Exists
- Event: `Issue.update`
- Has parent: `True`
- Current status: `"Done"`
- Previous status: `"In Progress"`
- Is test plan: `True`
- Parent has BuildTestCase: `True`
- Existing test case: `True` (found sub-issue "Test Case - Add user authentication")
- **Result**: ❌ Skip (C8 fails - test case already exists)

## Flow Diagram

```
Webhook Received
    │
    ├─ Event Type == "Issue" AND Action == "update"?
    │   ├─ NO → Ignore event
    │   └─ YES → Continue
    │
    ├─ Has parent? (parent_id is not None)
    │   ├─ NO → Ignore event (not a sub-issue)
    │   └─ YES → Continue
    │
    ├─ Current status == "Done"?
    │   ├─ NO → Ignore event
    │   └─ YES → Continue
    │
    ├─ Previous status != "Done"?
    │   ├─ NO → Ignore event (was already Done)
    │   └─ YES → Continue
    │
    ├─ Fetch issue and check: Is test plan issue?
    │   ├─ NO → Ignore event (not a test plan)
    │   └─ YES → Continue
    │
    ├─ Fetch parent issue and check: Has BuildTestCase label?
    │   ├─ NO → Skip (log: parent missing BuildTestCase label)
    │   └─ YES → Continue
    │
    ├─ Check for existing test case sub-issue
    │   ├─ EXISTS → Skip (return "skipped")
    │   └─ NOT EXISTS → Create test case sub-issue with title "Test Case - [parent title]"
    │
    └─ Return success/error
```

## Implementation Notes

### Execution Order:
1. **Event Validation** (C1-C2): Check event type and action
2. **Sub-Issue Check** (C3): Verify issue has a parent
3. **Status Transition Check** (C4-C5): Verify status changed TO Done (not already Done)
4. **Test Plan Detection** (C6): Fetch issue and verify it's a test plan sub-issue
5. **Label Check** (C7): Fetch parent issue and verify BuildTestCase label exists
6. **Duplicate Check** (C8): Query sub-issues and verify no test case already exists
7. **Creation**: If all conditions met, create test case sub-issue

### Key Implementation Details:

- **Parent Issue Fetching**: The parent issue is fetched **after** confirming the completed issue is a test plan (C6). This avoids unnecessary API calls for non-test-plan issues.

- **BuildTestCase Label Check**:
  - **Case-sensitive**: Must be exactly `"BuildTestCase"` (not "buildtestcase" or "Build Test Case")
  - **Explicit Boolean Comparison**: Uses `if has_label is True:` to prevent false positives from truthy values
  - **GraphQL Structure**: Labels accessed via `issue.labels.nodes[]` array structure
  - **Logging**: Comprehensive debug logging shows labels structure, each label checked, and final result with type

- **Test Case Detection** (C8):
  - Uses case-insensitive substring matching: `"test case" in title.lower()` OR `"implement test" in title.lower()`
  - New issues use format: `"Test Case - [parent title]"` (parent identifier NOT included)
  - Checks all existing sub-issues before creation to prevent duplicates

- **Condition Logic**:
  - Conditions C1-C7 must ALL be met simultaneously (AND logic) for test case creation
  - Condition C8 prevents duplicates but does not block creation if other conditions are met (idempotent check)

- **Title Format**:
  - Test case sub-issue title: `"Test Case - [parent title]"` (parent identifier NOT included)
  - Example: `"Test Case - Add user authentication"`

- **PR Naming**:
  - PR naming instructions included in issue description template
  - Format: `"Test Case - [parent title]"`
  - Note: PR titles are controlled by Cursor/GitHub, not the webhook handler. Instructions guide the agent.

### GraphQL Queries Used:

1. **Get Issue** (for C6 and C7):
   ```graphql
   query GetIssue($id: String!) {
     issue(id: $id) {
       id
       identifier
       title
       description
       state { name }
       labels { nodes { id name } }
       ...
     }
   }
   ```

2. **Get Sub-Issues** (for C8):
   ```graphql
   query GetSubIssues($parentId: ID!) {
     issues(filter: { parent: { id: { eq: $parentId } } }) {
       nodes {
         id
         identifier
         title
         state { name }
       }
     }
   }
   ```

## Label Requirements

To enable automatic test case creation:
1. The parent issue must have the label **"BuildTestCase"** assigned
2. The label name is **case-sensitive** - must match exactly: `BuildTestCase`
3. The label can be added at any time before the test plan is completed
4. If the label is removed after test case creation, it will not affect existing test cases

## Troubleshooting: Test Cases Not Being Created

If test case sub-issues are not being created, check each condition in order:

### Step 1: Verify Event is Received
- Check webhook logs to confirm `Issue.update` events are being received
- Verify the webhook handler is processing events successfully

### Step 2: Check C3 (Has Parent)
- **Issue**: Test plan sub-issue must have a `parentId` set
- **Check**: Look at webhook payload - `data.parentId` should NOT be `None`
- **Fix**: Ensure test plan sub-issue was created with `parent_id` parameter

### Step 3: Check C4-C5 (Status Transition)
- **Issue**: Status must transition TO "Done" (not already Done)
- **Check**: 
  - Current status: `data.state.name == "Done"`
  - Previous status: `updatedFrom.state.name != "Done"`
- **Fix**: Ensure test plan sub-issue status changes from non-Done to Done

### Step 4: Check C6 (Is Test Plan Issue)
- **Issue**: Completed issue must be identified as a test plan
- **Check**: Issue title must start with "Test plan:" OR contain "test plan" (case-insensitive)
- **Current Format**: `"Test plan - [parent title]"`
- **Fix**: Verify test plan sub-issue title matches expected format

### Step 5: Check C7 (BuildTestCase Label) ⚠️ **MOST COMMON ISSUE**
- **Issue**: Parent issue missing BuildTestCase label
- **Check**: 
  - Verify parent issue has label "BuildTestCase" (exact match, case-sensitive)
  - Check debug logs for: `"Checking labels for issue [identifier]"`
  - Look for: `"Label check result: has_label=False"`
- **Fix**: 
  - Add label "BuildTestCase" to parent issue (case-sensitive!)
  - Label must be added BEFORE test plan is completed
  - Verify label name is exactly `"BuildTestCase"` (not "buildtestcase", "Build Test Case", etc.)

### Step 6: Check C8 (Existing Test Case)
- **Issue**: Test case sub-issue already exists
- **Check**: Look for existing sub-issues with titles containing "test case" or "implement test"
- **Fix**: Delete existing test case sub-issue if you want to recreate it

### Debug Logging

Enable debug logging (`--debug` flag) and look for these log messages:

```
Checking if this is a test plan sub-issue...
This is a test plan sub-issue - checking parent for BuildTestCase label...
Fetched parent issue: [identifier]
Checking labels for issue [identifier]
Labels structure: {...}
Labels nodes: [...]
  Checking label: [label_name]
Label check result: has_label=[True/False] (type: [type])
```

**Key Log Messages:**
- ✅ `"Parent issue [id] has BuildTestCase label"` → Label found, should proceed
- ❌ `"Parent issue [id] does not have BuildTestCase label - skipping test case creation"` → Label missing
- ❌ `"Issue [id] is not a test plan issue"` → Title doesn't match test plan pattern
- ❌ `"Test case sub-issue already exists"` → Duplicate detected

### Common Issues Summary

| Issue | Symptom | Solution |
|-------|---------|----------|
| Missing BuildTestCase label | Test cases never created | Add "BuildTestCase" label to parent issue (case-sensitive) |
| Label added after test plan done | Test cases not created | Re-open and re-close test plan sub-issue after adding label |
| Wrong label name | Label exists but not detected | Verify exact spelling: "BuildTestCase" (case-sensitive) |
| Test plan title mismatch | C6 fails | Ensure test plan title contains "test plan" |
| Status not "Done" | C4 fails | Move test plan sub-issue to "Done" status |
| Already Done | C5 fails | Status must transition TO Done, not already be Done |
