"""Webhook handler for Linear issue events."""
import logging
import os
from pathlib import Path
from typing import Dict, Any, Optional
from linear_client import LinearClient
from config import Config

# Use the root logger configuration set in main.py
logger = logging.getLogger(__name__)


class WebhookHandler:
    """Handles Linear webhook events."""
    
    def __init__(self):
        self.client = LinearClient()
        self.cursor_agent_id = Config.CURSOR_AGENT_USER_ID
        self.done_status_name = Config.DONE_STATUS_NAME
        self.todo_status_name = Config.TODO_STATUS_NAME
        
        # Load template files
        self.templates_dir = Path(__file__).parent / "templates"
        self.test_plan_template = self._load_template("test_plan_description.md")
        self.test_case_template = self._load_template("test_case_description.md")
    
    def _load_template(self, filename: str) -> str:
        """Load a template file from the templates directory."""
        template_path = self.templates_dir / filename
        try:
            with open(template_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            logger.warning(f"Template file not found: {template_path}, using default")
            return ""
        except Exception as e:
            logger.error(f"Error loading template {filename}: {e}", exc_info=True)
            return ""
    
    def process_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Process a webhook event."""
        try:
            event_type = event.get("type")
            action = event.get("action")
            data = event.get("data", {})
            updated_from = event.get("updatedFrom", {})
            
            logger.info(f"Processing event: {event_type}.{action} for issue {data.get('id')}")
            logger.debug(f"Event type: {event_type}, Action: {action}")
            logger.debug(f"Event data: {data}")
            logger.debug(f"Updated from: {updated_from}")
            
            if event_type == "Issue" and action == "update":
                logger.debug("Event matches Issue.update - handling...")
                return self._handle_issue_update(data, updated_from)
            
            logger.debug(f"Ignoring event {event_type}.{action} - not handled")
            return {"status": "ignored", "reason": f"Event {event_type}.{action} not handled"}
        
        except Exception as e:
            logger.error(f"Error processing event: {e}", exc_info=True)
            return {"status": "error", "error": str(e)}
    
    def _handle_issue_update(self, data: Dict[str, Any], updated_from: Dict[str, Any]) -> Dict[str, Any]:
        """Handle issue update events."""
        issue_id = data.get("id")
        
        # Get delegateId from webhook data
        previous_delegate_id = updated_from.get("delegateId")
        delegate_id = data.get("delegateId")
        
        # If delegateId changed (present in updatedFrom), fetch current issue state
        # This ensures we have the accurate current delegateId, as Linear webhooks may not
        # always include it in the data object when it changes
        if previous_delegate_id is not None:
            logger.debug(f"delegateId changed (was: {previous_delegate_id}) - fetching current issue state")
            try:
                issue_data = self.client.get_issue(issue_id)
                if issue_data:
                    fetched_delegate_id = issue_data.get("delegate", {}).get("id") if issue_data.get("delegate") else None
                    logger.debug(f"Fetched current delegate_id from API: {fetched_delegate_id}")
                    delegate_id = fetched_delegate_id  # Always use fetched value when delegate changed
                    logger.debug(f"Using fetched delegate_id: {delegate_id}")
            except Exception as e:
                logger.warning(f"Failed to fetch issue {issue_id} to get delegate: {e}")
        
        # Fallback: extract from delegate object if delegateId field is missing
        if delegate_id is None and data.get("delegate"):
            delegate_id = data.get("delegate", {}).get("id")
        
        assignee_id = data.get("assigneeId")
        parent_id = data.get("parentId")
        status = data.get("state", {})  # Use 'state' not 'status'
        status_name = status.get("name") if status else None
        previous_assignee_id = updated_from.get("assigneeId")
        previous_status = updated_from.get("state", {})
        previous_status_name = previous_status.get("name") if previous_status else None
        
        logger.debug(f"Issue ID: {issue_id}")
        logger.debug(f"Delegate ID from data.delegateId: {data.get('delegateId')}")
        logger.debug(f"Delegate ID from data.delegate.id: {data.get('delegate', {}).get('id') if data.get('delegate') else None}")
        logger.debug(f"Final delegate_id: {delegate_id}")
        logger.debug(f"Previous delegate ID from updatedFrom: {previous_delegate_id}")
        logger.debug(f"Assignee ID: {assignee_id} (previous: {previous_assignee_id})")
        logger.debug(f"Parent ID: {parent_id}")
        logger.debug(f"Status: {status_name} (previous: {previous_status_name})")
        logger.debug(f"Cursor agent ID: {self.cursor_agent_id}")
        
        # Scenario 1: Detect Cursor delegation (AI agents use delegate, not assignee)
        logger.debug("=" * 60)
        logger.debug("Checking Scenario 1 conditions (Cursor delegation):")
        condition1 = delegate_id == self.cursor_agent_id
        condition2 = previous_delegate_id != self.cursor_agent_id
        condition3 = parent_id is None
        
        logger.debug(f"  Condition 1 - Current delegate is Cursor: {condition1}")
        logger.debug(f"    delegate_id ({delegate_id}) == cursor_agent_id ({self.cursor_agent_id})")
        logger.debug(f"  Condition 2 - Previous delegate was NOT Cursor: {condition2}")
        logger.debug(f"    previous_delegate_id ({previous_delegate_id}) != cursor_agent_id ({self.cursor_agent_id})")
        logger.debug(f"  Condition 3 - Issue is not a sub-issue: {condition3}")
        logger.debug(f"    parent_id is None: {parent_id is None} (parent_id = {parent_id})")
        
        if condition1 and condition2 and condition3:
            # Prevent recursive test plan creation - check if this issue is already a test plan/test case
            issue_title = data.get("title", "").lower()
            if "test plan" in issue_title or "test case" in issue_title or "implement test" in issue_title:
                logger.debug(f"Issue title '{data.get('title')}' indicates this is already a test plan/test case - skipping to prevent recursion")
                logger.debug("=" * 60)
                return {"status": "skipped", "reason": "Issue is already a test plan or test case"}
            
            logger.info(f"Detected Cursor delegation to issue {issue_id}")
            logger.debug("✓ All Scenario 1 conditions met - creating test plan sub-issue")
            logger.debug("=" * 60)
            return self._create_test_plan_subissue(issue_id, data)
        else:
            logger.debug("✗ Scenario 1 conditions NOT met:")
            if not condition1:
                logger.debug(f"  - FAILED: Current delegate ({delegate_id}) does not match Cursor agent ID ({self.cursor_agent_id})")
            if not condition2:
                logger.debug(f"  - FAILED: Previous delegate was already Cursor ({previous_delegate_id})")
            if not condition3:
                logger.debug(f"  - FAILED: Issue is a sub-issue (parent_id = {parent_id})")
            logger.debug("=" * 60)
        
        # Scenario 2: Detect test plan completion
        # DISABLED: Entry point removed - test case generation code kept for future use
        # Uncomment the block below to re-enable automatic test case creation
        """
        logger.debug("=" * 60)
        logger.debug("Checking Scenario 2 conditions (Test plan completion):")
        condition3 = parent_id is not None
        condition4 = status_name == self.done_status_name
        condition5 = previous_status_name != self.done_status_name
        
        logger.debug(f"  Condition C3 - Has parent (is sub-issue): {condition3}")
        logger.debug(f"    parent_id is not None: {parent_id is not None} (parent_id = {parent_id})")
        logger.debug(f"  Condition C4 - Current status is Done: {condition4}")
        logger.debug(f"    status_name ({status_name}) == done_status_name ({self.done_status_name})")
        logger.debug(f"  Condition C5 - Previous status was NOT Done: {condition5}")
        logger.debug(f"    previous_status_name ({previous_status_name}) != done_status_name ({self.done_status_name})")
        
        if condition3 and condition4 and condition5:
            logger.debug("✓ Initial Scenario 2 conditions met - checking if this is a test plan sub-issue...")
            # Check if this is a test plan sub-issue
            issue = self.client.get_issue(issue_id)
            if issue:
                issue_title = issue.get("title", "")
                logger.debug(f"  Condition C6 - Is test plan issue: Checking title '{issue_title}'")
                is_test_plan = self._is_test_plan_issue(issue)
                logger.debug(f"    _is_test_plan_issue returned: {is_test_plan}")
            else:
                is_test_plan = False
                logger.debug(f"  Condition C6 - Is test plan issue: FAILED (could not fetch issue)")
            
            if issue and is_test_plan:
                logger.debug("✓ Condition C6 passed - This is a test plan sub-issue")
                logger.debug("  Checking Condition C7 - Parent has BuildTestCase label...")
                # Fetch parent issue to check for BuildTestCase label
                parent_issue = self.client.get_issue(parent_id)
                if not parent_issue:
                    logger.warning(f"Failed to fetch parent issue {parent_id} - skipping test case creation")
                else:
                    logger.debug(f"Fetched parent issue: {parent_issue.get('identifier', parent_id)}")
                    has_label = self._has_build_test_case_label(parent_issue)
                    logger.debug(f"  Condition C7 - Parent has BuildTestCase label: {has_label}")
                    logger.debug(f"    Label check result: has_label={has_label} (type: {type(has_label).__name__})")
                    if has_label is True:
                        logger.info(f"Detected test plan completion for issue {issue_id} and parent has BuildTestCase label")
                        logger.debug("✓ All Scenario 2 conditions met - creating test case sub-issue")
                        logger.debug("=" * 60)
                        return self._create_test_case_subissue(parent_id, issue_id, issue)
                    else:
                        logger.debug(f"✗ Condition C7 FAILED: Parent issue {parent_id} does not have BuildTestCase label - skipping test case creation")
                        logger.debug("=" * 60)
            else:
                logger.debug(f"✗ Condition C6 FAILED: Issue {issue_id} is not a test plan issue (title: {issue.get('title') if issue else 'not found'})")
                logger.debug("=" * 60)
        else:
            logger.debug("✗ Scenario 2 initial conditions NOT met:")
            if not condition3:
                logger.debug(f"  - FAILED C3: Issue does not have a parent (parent_id = {parent_id})")
            if not condition4:
                logger.debug(f"  - FAILED C4: Current status ({status_name}) is not Done ({self.done_status_name})")
            if not condition5:
                logger.debug(f"  - FAILED C5: Previous status was already Done ({previous_status_name})")
            logger.debug("=" * 60)
        """
        
        logger.debug("No matching scenario - ignoring event")
        return {"status": "ignored", "reason": "No matching scenario"}
    
    def _is_test_plan_issue(self, issue: Dict[str, Any]) -> bool:
        """Check if an issue is a test plan sub-issue."""
        title = issue.get("title", "")
        return title.startswith("Test plan:") or "test plan" in title.lower()
    
    def _has_build_test_case_label(self, issue: Dict[str, Any]) -> bool:
        """Check if an issue has the BuildTestCase label."""
        labels_data = issue.get("labels", {})
        labels = labels_data.get("nodes", []) if isinstance(labels_data, dict) else []
        
        logger.debug(f"Checking labels for issue {issue.get('identifier', issue.get('id'))}")
        logger.debug(f"Labels structure: {labels_data}")
        logger.debug(f"Labels nodes: {labels}")
        
        for label in labels:
            label_name = label.get("name") if isinstance(label, dict) else None
            logger.debug(f"  Checking label: {label_name}")
            if label_name == "BuildTestCase":
                logger.debug(f"  ✓ Found BuildTestCase label!")
                return True
        
        logger.debug(f"  ✗ BuildTestCase label not found")
        return False
    
    def _create_test_plan_subissue(self, parent_id: str, parent_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a test plan sub-issue."""
        try:
            logger.debug(f"Creating test plan sub-issue for parent: {parent_id}")
            
            # Check if test plan sub-issue already exists
            logger.debug("Checking for existing test plan sub-issues...")
            existing_subissues = self.client.get_sub_issues(parent_id)
            logger.debug(f"Found {len(existing_subissues)} existing sub-issues")
            
            for subissue in existing_subissues:
                if self._is_test_plan_issue(subissue):
                    logger.info(f"Test plan sub-issue already exists for {parent_id}")
                    logger.debug(f"Existing sub-issue: {subissue.get('identifier')}")
                    return {"status": "skipped", "reason": "Test plan sub-issue already exists"}
            
            # Get parent issue details
            logger.debug(f"Fetching parent issue details: {parent_id}")
            parent_issue = self.client.get_issue(parent_id)
            if not parent_issue:
                logger.error(f"Parent issue not found: {parent_id}")
                return {"status": "error", "error": "Parent issue not found"}
            
            parent_identifier = parent_issue.get("identifier", parent_id)
            team_id = parent_data.get("teamId") or parent_issue.get("team", {}).get("id")
            
            # Get delegate from parent issue (should be Cursor agent)
            parent_delegate = parent_issue.get("delegate")
            parent_delegate_id = parent_delegate.get("id") if parent_delegate else None
            # Fallback to cursor_agent_id if parent doesn't have delegate (shouldn't happen, but be safe)
            delegate_id = parent_delegate_id or self.cursor_agent_id
            
            logger.debug(f"Parent identifier: {parent_identifier}, Team ID: {team_id}")
            logger.debug(f"Parent delegate ID: {parent_delegate_id}, Using delegate_id: {delegate_id}")
            
            if not team_id:
                logger.error("Team ID not found in parent data or issue")
                return {"status": "error", "error": "Team ID not found"}
            
            # Get TODO status ID
            logger.debug(f"Looking up status ID for '{self.todo_status_name}' in team {team_id}")
            status_id = self.client.find_status_id_by_name(team_id, self.todo_status_name)
            logger.debug(f"Status ID: {status_id}")
            
            # Create test plan sub-issue
            parent_title = parent_issue.get('title', 'Unknown')
            title = f"Test plan - {parent_title}"
            
            # Build parent URL
            team_key = parent_issue.get('team', {}).get('key', 'team')
            parent_url = f"https://linear.app/{team_key}/issue/{parent_identifier}"
            
            # Format template with variables
            description = self.test_plan_template.format(
                parent_identifier=parent_identifier,
                parent_url=parent_url,
                parent_title=parent_title
            )
            
            # Fallback to default if template is empty
            if not description.strip():
                description = f"""This issue is for creating a comprehensive test plan for {parent_identifier}.

**Parent Issue:** {parent_identifier}
**Original Issue:** [{parent_identifier}]({parent_url})

Please review the parent issue and create a detailed test plan covering:
- Functional test cases
- Edge cases
- Error scenarios
- Integration points
- Performance considerations (if applicable)
"""
            
            logger.debug(f"Creating issue with title: {title}")
            logger.debug(f"Issue parameters: team_id={team_id}, delegate_id={delegate_id}, parent_id={parent_id}, status_id={status_id}")
            
            try:
                result = self.client.create_issue(
                    team_id=team_id,
                    title=title,
                    description=description,
                    delegate_id=delegate_id,  # Use same delegate as parent
                    parent_id=parent_id,
                    status_id=status_id,
                )
                
                logger.debug(f"Create issue result: {result}")
                
                # create_issue returns {'success': True, 'issue': {...}} directly
                if result.get("success"):
                    issue = result.get("issue", {})
                    logger.info(f"Created test plan sub-issue: {issue.get('identifier')}")
                    logger.debug(f"Created issue details: {issue}")
                    return {
                        "status": "success",
                        "action": "created_test_plan_subissue",
                        "issue_id": issue.get("id"),
                        "issue_identifier": issue.get("identifier"),
                    }
                else:
                    logger.error(f"Failed to create test plan sub-issue. Result: {result}")
                    return {"status": "error", "error": f"Failed to create test plan sub-issue: {result}"}
            except Exception as e:
                logger.error(f"Exception creating test plan sub-issue: {e}", exc_info=True)
                return {"status": "error", "error": str(e)}
        
        except Exception as e:
            logger.error(f"Error creating test plan sub-issue: {e}", exc_info=True)
            return {"status": "error", "error": str(e)}
    
    def _create_test_case_subissue(
        self,
        parent_id: str,
        test_plan_issue_id: str,
        test_plan_issue: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create a test case implementation sub-issue."""
        try:
            logger.debug(f"Creating test case sub-issue for parent: {parent_id}, test plan: {test_plan_issue_id}")
            
            # Check if test case sub-issue already exists (Condition C8)
            logger.debug("Checking Condition C8 - Existing test case sub-issue...")
            existing_subissues = self.client.get_sub_issues(parent_id)
            logger.debug(f"Found {len(existing_subissues)} existing sub-issues")
            
            for subissue in existing_subissues:
                title = subissue.get("title", "")
                title_lower = title.lower()
                logger.debug(f"  Checking sub-issue: '{title}'")
                if "test case" in title_lower or "implement test" in title_lower:
                    logger.debug(f"✗ Condition C8 FAILED: Test case sub-issue already exists")
                    logger.info(f"Test case sub-issue already exists for {parent_id}")
                    logger.debug(f"Existing sub-issue: {subissue.get('identifier')} - '{title}'")
                    return {"status": "skipped", "reason": "Test case sub-issue already exists"}
            
            logger.debug(f"✓ Condition C8 passed: No existing test case sub-issue found")
            
            # Get parent issue details
            logger.debug(f"Fetching parent issue details: {parent_id}")
            parent_issue = self.client.get_issue(parent_id)
            if not parent_issue:
                logger.error(f"Parent issue not found: {parent_id}")
                return {"status": "error", "error": "Parent issue not found"}
            
            parent_identifier = parent_issue.get("identifier", parent_id)
            team_id = parent_issue.get("team", {}).get("id")
            
            # Get delegate from parent issue (should be Cursor agent)
            parent_delegate = parent_issue.get("delegate")
            parent_delegate_id = parent_delegate.get("id") if parent_delegate else None
            # Fallback to cursor_agent_id if parent doesn't have delegate (shouldn't happen, but be safe)
            delegate_id = parent_delegate_id or self.cursor_agent_id
            
            logger.debug(f"Parent identifier: {parent_identifier}, Team ID: {team_id}")
            logger.debug(f"Parent delegate ID: {parent_delegate_id}, Using delegate_id: {delegate_id}")
            
            if not team_id:
                logger.error("Team ID not found in parent issue")
                return {"status": "error", "error": "Team ID not found"}
            
            # Get test plan content
            test_plan_description = test_plan_issue.get("description", "")
            test_plan_identifier = test_plan_issue.get("identifier", test_plan_issue_id)
            logger.debug(f"Test plan identifier: {test_plan_identifier}")
            logger.debug(f"Test plan description length: {len(test_plan_description)} characters")
            
            # Get TODO status ID
            logger.debug(f"Looking up status ID for '{self.todo_status_name}' in team {team_id}")
            status_id = self.client.find_status_id_by_name(team_id, self.todo_status_name)
            logger.debug(f"Status ID: {status_id}")
            
            # Create test case sub-issue
            parent_title = parent_issue.get('title', 'Unknown')
            title = f"Test Case - {parent_title}"
            
            # Build URLs
            team_key = parent_issue.get('team', {}).get('key', 'team')
            test_plan_url = f"https://linear.app/{team_key}/issue/{test_plan_identifier}"
            
            # Format template with variables
            description = self.test_case_template.format(
                parent_identifier=parent_identifier,
                test_plan_identifier=test_plan_identifier,
                test_plan_url=test_plan_url,
                test_plan_description=test_plan_description,
                parent_title=parent_title
            )
            
            # Fallback to default if template is empty
            if not description.strip():
                description = f"""This issue is for implementing test cases based on the test plan.

**Parent Issue:** {parent_identifier}
**Test Plan:** [{test_plan_identifier}]({test_plan_url})

## Test Plan

{test_plan_description}

## Implementation Requirements

Please implement test cases based on the test plan above. The tests should:
- Follow the team's testing conventions
- Cover all scenarios outlined in the test plan
- Be well-structured and maintainable
- Include appropriate assertions and error handling
"""
            
            logger.debug(f"Creating issue with title: {title}")
            logger.debug(f"Issue parameters: team_id={team_id}, delegate_id={delegate_id}, parent_id={parent_id}, status_id={status_id}")
            
            try:
                result = self.client.create_issue(
                    team_id=team_id,
                    title=title,
                    description=description,
                    delegate_id=delegate_id,  # Use same delegate as parent
                    parent_id=parent_id,
                    status_id=status_id,
                )
                
                logger.debug(f"Create issue result: {result}")
                
                # create_issue returns {'success': True, 'issue': {...}} directly
                if result.get("success"):
                    issue = result.get("issue", {})
                    logger.info(f"Created test case sub-issue: {issue.get('identifier')}")
                    logger.debug(f"Created issue details: {issue}")
                    return {
                        "status": "success",
                        "action": "created_test_case_subissue",
                        "issue_id": issue.get("id"),
                        "issue_identifier": issue.get("identifier"),
                    }
                else:
                    logger.error(f"Failed to create test case sub-issue. Result: {result}")
                    return {"status": "error", "error": f"Failed to create test case sub-issue: {result}"}
            except Exception as e:
                logger.error(f"Exception creating test case sub-issue: {e}", exc_info=True)
                return {"status": "error", "error": str(e)}
        
        except Exception as e:
            logger.error(f"Error creating test case sub-issue: {e}", exc_info=True)
            return {"status": "error", "error": str(e)}
