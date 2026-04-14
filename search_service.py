"""SerpAPI search service for source-backed research"""
import os
import requests
import json
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
SERPAPI_URL = "https://serpapi.com/search"


def search_for_sources(query: str, num_results: int = 5) -> Dict[str, Any]:
    """
    Search for relevant sources using SerpAPI.
    
    Args:
        query: Search query string
        num_results: Number of results to return
    
    Returns:
        Dict with 'sources', 'snippets', and 'search_query'
    """
    if not SERPAPI_KEY:
        print("[SEARCH] ⚠️ SerpAPI key not configured. Using internal knowledge only.")
        return {
            "sources": [],
            "snippets": [],
            "search_query": query,
            "status": "no_api_key"
        }
    
    try:
        params = {
            "q": query,
            "api_key": SERPAPI_KEY,
            "num": num_results,
            "engine": "google"
        }
        
        print(f"\n[SEARCH] 🔍 Searching for: '{query}'")
        response = requests.get(SERPAPI_URL, params=params, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        
        # Extract organic results
        organic_results = data.get("organic_results", [])
        
        if not organic_results:
            print(f"[SEARCH] ⚠️ No results found for: {query}")
            return {
                "sources": [],
                "snippets": [],
                "search_query": query,
                "status": "no_results"
            }
        
        # Format sources and snippets
        sources = []
        snippets = []
        
        for result in organic_results[:num_results]:
            source = {
                "title": result.get("title", ""),
                "url": result.get("link", ""),
                "domain": result.get("source", "")
            }
            sources.append(source)
            
            snippet = f"Title: {result.get('title', '')}\n" \
                     f"Source: {result.get('source', '')}\n" \
                     f"Summary: {result.get('snippet', '')}"
            snippets.append(snippet)
        
        print(f"[SEARCH] ✅ Found {len(sources)} relevant sources")
        for i, src in enumerate(sources, 1):
            print(f"  {i}. {src['title'][:60]}... ({src['domain']})")
        
        return {
            "sources": sources,
            "snippets": snippets,
            "search_query": query,
            "status": "success"
        }
        
    except requests.exceptions.RequestException as e:
        print(f"[SEARCH] ❌ Error contacting SerpAPI: {e}")
        return {
            "sources": [],
            "snippets": [],
            "search_query": query,
            "status": "error",
            "error": str(e)
        }
    except Exception as e:
        print(f"[SEARCH] ❌ Unexpected error: {e}")
        return {
            "sources": [],
            "snippets": [],
            "search_query": query,
            "status": "error",
            "error": str(e)
        }


def format_sources_for_prompt(search_result: Dict[str, Any]) -> str:
    """
    Format search results into a prompt-friendly string.
    
    Args:
        search_result: Result from search_for_sources()
    
    Returns:
        Formatted string with sources and snippets
    """
    if search_result.get("status") == "no_api_key":
        return "\n[NOTE] Using internal knowledge (SerpAPI not configured)"
    
    if search_result.get("status") in ["no_results", "error"]:
        return f"\n[NOTE] {search_result.get('error', 'No reliable sources found')}. Using internal knowledge as fallback."
    
    if not search_result.get("snippets"):
        return "\n[NOTE] No sources found. Using internal knowledge."
    
    formatted = "\n\n[SOURCES RETRIEVED FROM SERPAPI]\n"
    formatted += f"Search Query: {search_result['search_query']}\n\n"
    
    formatted += "Relevant Sources:\n"
    for i, snippet in enumerate(search_result["snippets"], 1):
        formatted += f"\n--- Source {i} ---\n{snippet}\n"
    
    formatted += "\n[END OF SOURCES]\n\n"
    formatted += "IMPORTANT: Use ONLY the information from these verified sources. If sources don't contain specific information, state that explicitly.\n"
    
    return formatted


def search_for_outline(title: str, notes: str) -> Dict[str, Any]:
    """Search for information to support outline generation"""
    query = f"{title} {notes}".strip()
    return search_for_sources(query, num_results=5)


def search_for_chapter(chapter_title: str, book_title: str) -> Dict[str, Any]:
    """Search for information to support chapter generation"""
    query = f"{book_title} {chapter_title}".strip()
    return search_for_sources(query, num_results=5)
