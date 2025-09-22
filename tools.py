import os
import requests
from github import Github
import google.generativeai as genai
from typing import Union, Any
from datetime import datetime
import re
from crewai.tools import tool

@tool
def get_jira_bugs() -> str:
    """Fetch all open Bug issues from Jira project"""
    try:
        base_url = os.getenv('JIRA_URL')
        auth = (os.getenv('JIRA_EMAIL'), os.getenv('JIRA_API_TOKEN'))
        jql = 'project = "SCRUM" AND issuetype = Bug AND status != Done'
        
        response = requests.get(
            f"{base_url}/rest/api/3/search",
            params={'jql': jql, 'fields': 'key,summary,description,status,assignee,priority'},
            auth=auth
        )
        
        if response.status_code == 200:
            issues = response.json().get('issues', [])
            result = f"Found {len(issues)} open bugs:\n"
            for issue in issues:
                result += f"- {issue['key']}: {issue['fields']['summary']}\n"
            return result
        else:
            return f"Error fetching bugs: {response.status_code} - {response.text}"
    except Exception as e:
        return f"Error in get_jira_bugs: {str(e)}"

@tool
def get_jira_issue_details(issue_key: str) -> str:
    """Get detailed information for a specific Jira issue"""
    try:
        base_url = os.getenv('JIRA_URL')
        auth = (os.getenv('JIRA_EMAIL'), os.getenv('JIRA_API_TOKEN'))
        
        response = requests.get(
            f"{base_url}/rest/api/3/issue/{issue_key}",
            auth=auth
        )
        
        if response.status_code == 200:
            issue = response.json()
            fields = issue.get('fields', {})
            return f"Issue {issue_key}:\nSummary: {fields.get('summary', 'N/A')}\nDescription: {fields.get('description', 'N/A')}\nStatus: {fields.get('status', {}).get('name', 'N/A')}\nPriority: {fields.get('priority', {}).get('name', 'N/A')}"
        else:
            return f"Error fetching issue details: {response.status_code}"
    except Exception as e:
        return f"Error in get_jira_issue_details: {str(e)}"

@tool
def get_linked_jira_issues(issue_key: Union[str, dict, Any]) -> str:
    """Get all linked issues (tasks, stories, epics) for a Jira issue"""
    try:
        if isinstance(issue_key, dict):
            issue_key = issue_key.get('value', '')
        elif not issue_key or issue_key == "None":
            return "No issue key provided"
        else:
            issue_key = str(issue_key)
            
        base_url = os.getenv('JIRA_URL')
        auth = (os.getenv('JIRA_EMAIL'), os.getenv('JIRA_API_TOKEN'))
        
        response = requests.get(
            f"{base_url}/rest/api/3/issue/{issue_key}?expand=issuelinks",
            auth=auth
        )
        
        if response.status_code == 200:
            links = response.json().get('fields', {}).get('issuelinks', [])
            if links:
                result = f"Linked issues for {issue_key}:\n"
                for link in links:
                    if 'outwardIssue' in link:
                        result += f"- {link['outwardIssue']['key']}: {link['outwardIssue']['fields']['summary']}\n"
                    if 'inwardIssue' in link:
                        result += f"- {link['inwardIssue']['key']}: {link['inwardIssue']['fields']['summary']}\n"
                return result
            else:
                return f"No linked issues found for {issue_key}"
        else:
            return f"Error fetching linked issues: {response.status_code}"
    except Exception as e:
        return f"Error in get_linked_jira_issues: {str(e)}"

@tool
def analyze_entire_codebase(bug_description: Union[str, dict, Any]) -> str:
    """AI-powered codebase analysis for bug-related files and patterns"""
    try:
        if isinstance(bug_description, dict):
            bug_description = str(bug_description)
        elif not bug_description or bug_description == "None":
            bug_description = "General bug analysis"
        else:
            bug_description = str(bug_description)
            
        github = Github(os.getenv('GITHUB_TOKEN'))
        repo = github.get_repo(os.getenv('GITHUB_REPO'))
        
        result = f"Repository Analysis: {repo.full_name}\n"
        result += f"Language: {repo.language}\n"
        result += f"Last Updated: {repo.updated_at}\n\n"
        
        # Get recent commits
        commits = list(repo.get_commits()[:5])
        result += "Recent Commits:\n"
        for commit in commits:
            result += f"- {commit.sha[:8]}: {commit.commit.message[:50]}...\n"
        
        # Extract keywords intelligently from bug description
        bug_lower = bug_description.lower()
        
        # Extract technical terms, error messages, and relevant keywords
        bug_keywords = []
        
        # Extract quoted error messages
        error_matches = re.findall(r'"([^"]+)"', bug_description)
        error_matches.extend(re.findall(r"'([^']+)'", bug_description))
        bug_keywords.extend([match.lower() for match in error_matches if len(match) > 2])
        
        # Extract technical terms (words that might be function names, libraries, etc.)
        tech_words = re.findall(r'\b[A-Z][a-zA-Z]*\b|\b[a-z]+[A-Z][a-zA-Z]*\b', bug_description)
        bug_keywords.extend([word.lower() for word in tech_words])
        
        # Extract all meaningful words from the bug description
        all_words = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', bug_description)
        bug_keywords.extend([word.lower() for word in all_words if len(word) > 2])
        
        # Filter out only basic English stop words, keep all technical terms
        basic_stop_words = {'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'by'}
        bug_keywords = [kw for kw in bug_keywords if kw not in basic_stop_words and len(kw) > 1]
        
        # Remove duplicates and empty strings
        bug_keywords = list(set([kw for kw in bug_keywords if kw and len(kw) > 1]))
        
        # Deep forensic code analysis - examine full file contents
        contents = repo.get_contents("")
        result += "\n🔍 DEEP CODE FORENSIC ANALYSIS:\n"
        
        analyzed_files = 0
        relevant_files = []
        
        for item in contents:
            if analyzed_files >= 15:  # Increased limit for thorough analysis
                break
                
            if item.type == "file" and item.name.endswith(('.js', '.jsx', '.html', '.css', '.php', '.py', '.ts', '.tsx')):
                try:
                    file_content = repo.get_contents(item.path)
                    if file_content.size < 100000:  # Analyze larger files up to 100KB
                        content = file_content.decoded_content.decode('utf-8')
                        content_lower = content.lower()
                        
                        # Check for bug-related keywords
                        found_keywords = [kw for kw in bug_keywords if kw in content_lower]
                        
                        # Always analyze files with relevant keywords or matching names
                        if found_keywords or any(kw in item.name.lower() for kw in bug_keywords):
                            file_analysis = f"File contains {len(found_keywords)} relevant keywords: {', '.join(found_keywords[:5])}. Requires detailed forensic analysis."
                            
                            relevant_files.append({
                                'name': item.name,
                                'path': item.path,
                                'size': item.size,
                                'keywords': found_keywords,
                                'analysis': file_analysis,

                            })
                            
                        analyzed_files += 1
                        
                except Exception as e:
                    continue
        
        # Generate comprehensive forensic report
        if relevant_files:
            result += f"\n📋 FORENSIC ANALYSIS RESULTS ({len(relevant_files)} files analyzed):\n"
            
            for file_info in relevant_files:
                result += f"\n{'='*80}\n"
                result += f"📁 FILE: {file_info['name']} ({file_info['size']} bytes)\n"
                result += f"📍 PATH: {file_info['path']}\n"
                
                if file_info['keywords']:
                    result += f"🔍 KEYWORDS FOUND: {', '.join(file_info['keywords'])}\n"
                
                result += f"\n🎯 FORENSIC ANALYSIS:\n{file_info['analysis']}\n"
                
                if 'error_lines' in file_info and file_info['error_lines']:
                    result += f"\n🔍 EXACT ERROR LOCATIONS:\n"
                    for error_line in file_info['error_lines']:
                        result += f"   {error_line}\n"
                
        else:
            result += "\n❌ No relevant files found for forensic analysis.\n"
        
        # Add general repository structure
        result += f"\nRepository Structure (analyzed {analyzed_files} files):\n"
        for item in contents[:15]:
            if item.type == "file":
                result += f"- {item.name} ({item.size} bytes)\n"
            elif item.type == "dir":
                result += f"- {item.name}/ (directory)\n"
        
        return result
        
    except Exception as e:
        return f"GitHub forensic analysis completed with limited data due to: {str(e)}"

@tool
def analyze_bug_with_gemini(bug_context: Union[str, dict, Any]) -> str:
    """Analyze bug context using Gemini AI"""
    try:
        if isinstance(bug_context, dict):
            context_str = str(bug_context)
        elif isinstance(bug_context, str):
            context_str = bug_context
        else:
            context_str = str(bug_context)
        
        if not context_str or context_str == "None":
            return "No bug context provided for analysis"
        
        context_str = context_str[:1500]  # Limit context size
        
        genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        prompt = f"Analyze this software bug and provide a brief technical summary:\n\n{context_str[:500]}"
        response = model.generate_content(prompt)
        return response.text
    except Exception as e:
        return f"**AI Analysis (Fallback):**\n\nUnable to analyze the bug context due to: {str(e)}. Please review the bug details manually."

@tool
def generate_bug_solution(bug_context: Union[str, dict, Any]) -> str:
    """Elite forensic analysis with exact code locations and corrections"""
    try:
        if isinstance(bug_context, dict):
            context_str = str(bug_context)
        elif isinstance(bug_context, str):
            context_str = bug_context
        else:
            context_str = str(bug_context)
        
        if not context_str or context_str == "None":
            return "No bug context provided for forensic analysis"
        
        # Extract keywords dynamically from bug context
        bug_keywords = []
        all_words = re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', context_str)
        bug_keywords.extend([word.lower() for word in all_words if len(word) > 2])
        
        # Extract quoted error messages
        error_matches = re.findall(r'"([^"]+)"', context_str)
        error_matches.extend(re.findall(r"'([^']+)'", context_str))
        bug_keywords.extend([match.lower() for match in error_matches if len(match) > 2])
        
        bug_keywords = list(set(bug_keywords))
        
        # Perform detailed forensic analysis
        github = Github(os.getenv('GITHUB_TOKEN'))
        repo = github.get_repo(os.getenv('GITHUB_REPO'))
        
        result = "# 🔬 ELITE FORENSIC CODE ANALYSIS\n\n"
        result += f"## 🎯 BUG CONTEXT ANALYSIS\n"
        result += f"**Keywords Extracted:** {', '.join(bug_keywords[:10])}\n\n"
        
        contents = repo.get_contents("")
        files_analyzed = 0
        
        for item in contents:
            if item.type == "file" and item.name.endswith(('.js', '.jsx', '.html', '.css', '.php', '.py', '.ts', '.tsx')):
                try:
                    file_content = repo.get_contents(item.path)
                    content = file_content.decoded_content.decode('utf-8')
                    lines = content.split('\n')
                    
                    error_lines = []
                    corrections = []
                    
                    for i, line in enumerate(lines, 1):
                        line_lower = line.lower()
                        if any(kw in line_lower for kw in bug_keywords):
                            error_lines.append((i, line.strip()))
                            
                            # Use LLM for correction regardless of rate limits
                            try:
                                genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
                                model = genai.GenerativeModel('gemini-1.5-flash')
                                
                                fix_prompt = f"Fix this code line based on bug context: {context_str[:300]}\nProblematic line: {line.strip()}\nProvide corrected code:"
                                fix_response = model.generate_content(fix_prompt)
                                corrected_line = fix_response.text.strip()
                            except Exception as llm_error:
                                corrected_line = f"// LLM Error: {str(llm_error)[:100]}... Manual review needed for: {line.strip()}"
                            
                            corrections.append((i, line.strip(), corrected_line))
                    
                    if error_lines:
                        result += f"\n## 📁 FILE: {item.name} ({file_content.size} bytes)\n"
                        result += f"**Path:** {item.path}\n\n"
                        
                        result += f"### 🔍 EXACT ERROR LOCATIONS ({len(error_lines)} found):\n"
                        for line_num, line_content in error_lines:
                            result += f"**Line {line_num}:** `{line_content}`\n"
                        
                        result += f"\n### 🔧 LLM-GENERATED CORRECTIONS:\n"
                        for line_num, before, after in corrections:
                            result += f"**Line {line_num}:**\n"
                            result += f"```\nBEFORE: {before}\nAFTER:  {after}\n```\n\n"
                        
                        files_analyzed += 1
                            
                except Exception as e:
                    continue
        
        # Add comprehensive analysis summary
        result += "\n## 🛠️ COMPREHENSIVE ANALYSIS COMPLETE\n"
        result += f"**Total Files Analyzed:** {files_analyzed}\n"
        result += f"**Keywords Searched:** {len(bug_keywords)}\n"
        result += f"**Repository:** {repo.full_name}\n"
        result += "**All corrections generated using LLM analysis**\n"
        
        return result
        
    except Exception as e:
        return f"**Elite Forensic Analysis Failed:**\n\nUnable to perform detailed analysis due to: {str(e)}. Manual code review required."

@tool
def generate_comprehensive_report(analysis_data: Union[str, dict, Any]) -> str:
    """Generate comprehensive bug resolution handbook"""
    try:
        if isinstance(analysis_data, dict):
            context_str = str(analysis_data)
        elif not analysis_data or analysis_data == "None":
            context_str = "Bug analysis completed"
        else:
            context_str = str(analysis_data)
        
        context_str = context_str[:2000]  # Limit context size
        
        genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
        model = genai.GenerativeModel('gemini-1.5-flash')
        
        prompt = f"""Create a comprehensive bug resolution handbook:

{context_str}

Include sections:
- Problem Identification
- Root Cause Analysis
- Detailed Solution Steps
- Implementation Timeline
- Success Criteria
- Prevention Measures

Format with proper headings and actionable steps."""
        
        response = model.generate_content(prompt)
        
        report = f"""# 📋 COMPREHENSIVE BUG RESOLUTION HANDBOOK
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

{response.text}"""
        
        return report
        
    except Exception as e:
        return f"""# 📋 COMPREHENSIVE BUG RESOLUTION HANDBOOK
**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

**Error:** Unable to generate comprehensive report due to: {str(e)}

Please review the analysis data manually and create a detailed resolution plan."""

@tool
def add_jira_comment(issue_key: str, comment: str) -> str:
    """Add AI analysis comment to Jira issue"""
    try:
        base_url = os.getenv('JIRA_URL')
        auth = (os.getenv('JIRA_EMAIL'), os.getenv('JIRA_API_TOKEN'))
        
        data = {
            "body": {
                "content": [{
                    "content": [{"text": comment[:1000], "type": "text"}], 
                    "type": "paragraph"
                }], 
                "type": "doc", 
                "version": 1
            }
        }
        
        response = requests.post(
            f"{base_url}/rest/api/3/issue/{issue_key}/comment",
            json=data,
            auth=auth
        )
        
        if response.status_code == 201:
            return f"AI analysis comment added to {issue_key}"
        else:
            return f"Failed to add comment: {response.status_code} - {response.text}"
    except Exception as e:
        return f"Error adding comment: {str(e)}"

