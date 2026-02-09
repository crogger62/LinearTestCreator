"""Linear GraphQL API client."""
import httpx
import logging
from typing import Optional, Dict, Any
from config import Config

logger = logging.getLogger(__name__)


class LinearClient:
    """Client for interacting with Linear GraphQL API."""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or Config.LINEAR_API_KEY
        self.url = Config.LINEAR_API_URL
        self.headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json",
        }
        logger.debug(f"LinearClient initialized with URL: {self.url}")
    
    def _execute_query(self, query: str, variables: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute a GraphQL query/mutation."""
        payload = {"query": query}
        if variables:
            payload["variables"] = variables
        
        logger.debug(f"Executing GraphQL query to {self.url}")
        logger.debug(f"Query: {query[:200]}...")  # Log first 200 chars
        if variables:
            logger.debug(f"Variables: {variables}")
        
        with httpx.Client() as client:
            response = client.post(
                self.url,
                headers=self.headers,
                json=payload,
                timeout=30.0
            )
            logger.debug(f"Response status: {response.status_code}")
            
            try:
                result = response.json()
            except Exception as e:
                logger.error(f"Failed to parse JSON response: {e}")
                logger.error(f"Response text: {response.text}")
                response.raise_for_status()
                return {}
            
            # Log full response in debug mode
            logger.debug(f"Full response: {result}")
            
            # Check for GraphQL errors first (even on 200 status)
            if "errors" in result:
                error_details = result.get("errors", [])
                logger.error(f"GraphQL errors: {error_details}")
                # Log each error in detail
                for error in error_details:
                    logger.error(f"  Error message: {error.get('message', 'Unknown error')}")
                    logger.error(f"  Error locations: {error.get('locations', [])}")
                    logger.error(f"  Error path: {error.get('path', [])}")
                    logger.error(f"  Full error: {error}")
                error_messages = [e.get('message', str(e)) for e in error_details]
                raise Exception(f"GraphQL errors: {error_messages}")
            
            # Check HTTP status after checking GraphQL errors
            if response.status_code != 200:
                error_body = result if isinstance(result, dict) else {"message": response.text}
                logger.error(f"HTTP {response.status_code} error: {error_body}")
                response.raise_for_status()
            
            logger.debug("GraphQL query executed successfully")
            return result.get("data", {})
    
    def get_issue(self, issue_id: str) -> Optional[Dict[str, Any]]:
        """Get issue details by ID."""
        query = """
        query GetIssue($id: String!) {
            issue(id: $id) {
                id
                identifier
                title
                description
                assignee {
                    id
                    name
                }
                delegate {
                    id
                    name
                }
                parent {
                    id
                    identifier
                }
                state {
                    id
                    name
                }
                team {
                    id
                    key
                }
                labels {
                    nodes {
                        id
                        name
                    }
                }
            }
        }
        """
        
        result = self._execute_query(query, {"id": issue_id})
        return result.get("issue")
    
    def get_team_statuses(self, team_id: str) -> list[Dict[str, Any]]:
        """Get all statuses for a team."""
        query = """
        query GetTeamStatuses($teamId: String!) {
            team(id: $teamId) {
                states {
                    nodes {
                        id
                        name
                        type
                    }
                }
            }
        }
        """
        
        result = self._execute_query(query, {"teamId": team_id})
        team = result.get("team", {})
        states = team.get("states", {}).get("nodes", [])
        return states
    
    def create_issue(
        self,
        team_id: str,
        title: str,
        description: Optional[str] = None,
        assignee_id: Optional[str] = None,
        delegate_id: Optional[str] = None,
        parent_id: Optional[str] = None,
        status_id: Optional[str] = None,
        label_ids: Optional[list[str]] = None,
    ) -> Dict[str, Any]:
        """Create a new issue."""
        mutation = """
        mutation CreateIssue(
            $teamId: String!
            $title: String!
            $description: String
            $assigneeId: String
            $delegateId: String
            $parentId: String
            $stateId: String
            $labelIds: [String!]
        ) {
            issueCreate(
                input: {
                    teamId: $teamId
                    title: $title
                    description: $description
                    assigneeId: $assigneeId
                    delegateId: $delegateId
                    parentId: $parentId
                    stateId: $stateId
                    labelIds: $labelIds
                }
            ) {
                success
                issue {
                    id
                    identifier
                    title
                }
            }
        }
        """
        
        variables = {
            "teamId": team_id,
            "title": title,
            "description": description,
            "assigneeId": assignee_id,
            "delegateId": delegate_id,
            "parentId": parent_id,
            "stateId": status_id,
            "labelIds": label_ids,
        }
        
        # Remove None values
        variables = {k: v for k, v in variables.items() if v is not None}
        
        result = self._execute_query(mutation, variables)
        return result.get("issueCreate", {})
    
    def update_issue_description(self, issue_id: str, description: str) -> Dict[str, Any]:
        """Update issue description."""
        mutation = """
        mutation UpdateIssue($id: String!, $description: String!) {
            issueUpdate(id: $id, input: { description: $description }) {
                success
                issue {
                    id
                    description
                }
            }
        }
        """
        
        result = self._execute_query(mutation, {"id": issue_id, "description": description})
        return result.get("issueUpdate", {})
    
    def get_sub_issues(self, parent_id: str) -> list[Dict[str, Any]]:
        """Get all sub-issues of a parent issue."""
        # Query issues filtered by parentId instead of using children field
        query = """
        query GetSubIssues($parentId: ID!) {
            issues(filter: { parent: { id: { eq: $parentId } } }) {
                nodes {
                    id
                    identifier
                    title
                    state {
                        name
                    }
                }
            }
        }
        """
        
        result = self._execute_query(query, {"parentId": parent_id})
        issues = result.get("issues", {})
        children = issues.get("nodes", [])
        return children
    
    def find_status_id_by_name(self, team_id: str, status_name: str) -> Optional[str]:
        """Find status ID by name for a team."""
        statuses = self.get_team_statuses(team_id)
        for status in statuses:
            if status.get("name") == status_name:
                return status.get("id")
        return None
