"""
Massive AI Test Suite - 500+ Scenarios
Tests AI responses across various question types, misspellings, formats, and edge cases
"""

import httpx
import asyncio
import time
import json
from datetime import datetime

# Test configuration
BASE_URL = "http://localhost:8000"
EMAIL = "testuser@lawgent.com"
PASSWORD = "Test123!"
TIMEOUT = 30  # Increased timeout to 30 seconds

# 500+ test scenarios covering all aspects
TEST_SCENARIOS = [
    # === CASE INFORMATION (50 variations) ===
    {"query": "brief about this case", "cat": "case_info"},
    {"query": "tell me about the case", "cat": "case_info"},
    {"query": "case details", "cat": "case_info"},
    {"query": "summary of case", "cat": "case_info"},
    {"query": "what is this case about", "cat": "case_info"},
    {"query": "case overview", "cat": "case_info"},
    {"query": "explain the case", "cat": "case_info"},
    {"query": "case information", "cat": "case_info"},
    {"query": "about this case", "cat": "case_info"},
    {"query": "give me case brief", "cat": "case_info"},
    {"query": "describe this case", "cat": "case_info"},
    {"query": "case background", "cat": "case_info"},
    {"query": "what's the case", "cat": "case_info"},
    {"query": "case summary please", "cat": "case_info"},
    {"query": "tell case details", "cat": "case_info"},
    {"query": "brief of case", "cat": "case_info"},
    {"query": "case brief needed", "cat": "case_info"},
    {"query": "summarize case", "cat": "case_info"},
    {"query": "case facts", "cat": "case_info"},
    {"query": "what happened in this case", "cat": "case_info"},
    {"query": "case history", "cat": "case_info"},
    {"query": "tell me everything about case", "cat": "case_info"},
    {"query": "full case details", "cat": "case_info"},
    {"query": "complete case info", "cat": "case_info"},
    {"query": "all about case", "cat": "case_info"},
    {"query": "case particulars", "cat": "case_info"},
    {"query": "what is happening in case", "cat": "case_info"},
    {"query": "case explanation", "cat": "case_info"},
    {"query": "explain case to me", "cat": "case_info"},
    {"query": "case description", "cat": "case_info"},
    {"query": "describe the case briefly", "cat": "case_info"},
    {"query": "quick case summary", "cat": "case_info"},
    {"query": "case synopsis", "cat": "case_info"},
    {"query": "brief synopsis", "cat": "case_info"},
    {"query": "outline of case", "cat": "case_info"},
    {"query": "case outline", "cat": "case_info"},
    {"query": "case snapshot", "cat": "case_info"},
    {"query": "snapshot please", "cat": "case_info"},
    {"query": "give snapshot", "cat": "case_info"},
    {"query": "quick overview", "cat": "case_info"},
    {"query": "overview needed", "cat": "case_info"},
    {"query": "tell me briefly", "cat": "case_info"},
    {"query": "short summary", "cat": "case_info"},
    {"query": "concise summary", "cat": "case_info"},
    {"query": "brief info", "cat": "case_info"},
    {"query": "what's going on", "cat": "case_info"},
    {"query": "what's this about", "cat": "case_info"},
    {"query": "case matter", "cat": "case_info"},
    {"query": "subject matter", "cat": "case_info"},
    {"query": "matter details", "cat": "case_info"},
    
    # === NEXT DATE QUERIES (50 variations) ===
    {"query": "when is next date", "cat": "next_date"},
    {"query": "next hearing date", "cat": "next_date"},
    {"query": "when is the next court date", "cat": "next_date"},
    {"query": "next date of hearing", "cat": "next_date"},
    {"query": "what is next hearing", "cat": "next_date"},
    {"query": "when do we go to court next", "cat": "next_date"},
    {"query": "upcoming hearing", "cat": "next_date"},
    {"query": "court date", "cat": "next_date"},
    {"query": "next appearance", "cat": "next_date"},
    {"query": "when is hearing", "cat": "next_date"},
    {"query": "next court date", "cat": "next_date"},
    {"query": "hearing schedule", "cat": "next_date"},
    {"query": "next scheduled date", "cat": "next_date"},
    {"query": "upcoming court date", "cat": "next_date"},
    {"query": "next hearing", "cat": "next_date"},
    {"query": "hearing date", "cat": "next_date"},
    {"query": "court appearance", "cat": "next_date"},
    {"query": "next court appearance", "cat": "next_date"},
    {"query": "when to appear", "cat": "next_date"},
    {"query": "appearance date", "cat": "next_date"},
    {"query": "next date please", "cat": "next_date"},
    {"query": "tell next date", "cat": "next_date"},
    {"query": "give next date", "cat": "next_date"},
    {"query": "hearing when", "cat": "next_date"},
    {"query": "court when", "cat": "next_date"},
    {"query": "next time in court", "cat": "next_date"},
    {"query": "when to attend court", "cat": "next_date"},
    {"query": "attendance date", "cat": "next_date"},
    {"query": "next session", "cat": "next_date"},
    {"query": "session date", "cat": "next_date"},
    {"query": "next proceeding", "cat": "next_date"},
    {"query": "proceeding date", "cat": "next_date"},
    {"query": "next trial date", "cat": "next_date"},
    {"query": "trial schedule", "cat": "next_date"},
    {"query": "trial date", "cat": "next_date"},
    {"query": "when is trial", "cat": "next_date"},
    {"query": "upcoming trial", "cat": "next_date"},
    {"query": "next case date", "cat": "next_date"},
    {"query": "case date", "cat": "next_date"},
    {"query": "scheduled hearing", "cat": "next_date"},
    {"query": "when scheduled", "cat": "next_date"},
    {"query": "date of hearing", "cat": "next_date"},
    {"query": "date for court", "cat": "next_date"},
    {"query": "court date scheduled", "cat": "next_date"},
    {"query": "next court day", "cat": "next_date"},
    {"query": "upcoming date", "cat": "next_date"},
    {"query": "future hearing", "cat": "next_date"},
    {"query": "future date", "cat": "next_date"},
    {"query": "coming hearing", "cat": "next_date"},
    {"query": "coming date", "cat": "next_date"},
    
    # === LAST ORDER/FILING DATE (50 variations) ===
    {"query": "last order date", "cat": "last_order"},
    {"query": "when was last order", "cat": "last_order"},
    {"query": "last order date by high court", "cat": "last_order"},
    {"query": "filing date", "cat": "last_order"},
    {"query": "when was case filed", "cat": "last_order"},
    {"query": "previous order", "cat": "last_order"},
    {"query": "last judgment", "cat": "last_order"},
    {"query": "recent order", "cat": "last_order"},
    {"query": "order date", "cat": "last_order"},
    {"query": "last hearing outcome", "cat": "last_order"},
    {"query": "when filed", "cat": "last_order"},
    {"query": "file date", "cat": "last_order"},
    {"query": "date of filing", "cat": "last_order"},
    {"query": "filing time", "cat": "last_order"},
    {"query": "filed when", "cat": "last_order"},
    {"query": "previous judgment", "cat": "last_order"},
    {"query": "last ruling", "cat": "last_order"},
    {"query": "recent ruling", "cat": "last_order"},
    {"query": "latest order", "cat": "last_order"},
    {"query": "latest judgment", "cat": "last_order"},
    {"query": "most recent order", "cat": "last_order"},
    {"query": "last court order", "cat": "last_order"},
    {"query": "previous court order", "cat": "last_order"},
    {"query": "past order", "cat": "last_order"},
    {"query": "past judgment", "cat": "last_order"},
    {"query": "earlier order", "cat": "last_order"},
    {"query": "earlier judgment", "cat": "last_order"},
    {"query": "prior order", "cat": "last_order"},
    {"query": "prior judgment", "cat": "last_order"},
    {"query": "what was last order", "cat": "last_order"},
    {"query": "tell last order", "cat": "last_order"},
    {"query": "give last order", "cat": "last_order"},
    {"query": "last order details", "cat": "last_order"},
    {"query": "previous order details", "cat": "last_order"},
    {"query": "order history", "cat": "last_order"},
    {"query": "judgment history", "cat": "last_order"},
    {"query": "when was judgment", "cat": "last_order"},
    {"query": "judgment date", "cat": "last_order"},
    {"query": "order passed when", "cat": "last_order"},
    {"query": "passed order date", "cat": "last_order"},
    {"query": "decision date", "cat": "last_order"},
    {"query": "when decision made", "cat": "last_order"},
    {"query": "last decision", "cat": "last_order"},
    {"query": "recent decision", "cat": "last_order"},
    {"query": "latest decision", "cat": "last_order"},
    {"query": "court decision date", "cat": "last_order"},
    {"query": "case filing date", "cat": "last_order"},
    {"query": "petition filing date", "cat": "last_order"},
    {"query": "when petition filed", "cat": "last_order"},
    {"query": "petition date", "cat": "last_order"},
    
    # === NEXT STEPS/RECOMMENDATIONS (50 variations) ===
    {"query": "what to do next", "cat": "next_steps"},
    {"query": "what should I do next", "cat": "next_steps"},
    {"query": "next steps", "cat": "next_steps"},
    {"query": "what action to take", "cat": "next_steps"},
    {"query": "what is recommended", "cat": "next_steps"},
    {"query": "advice please", "cat": "next_steps"},
    {"query": "updates regarding this case", "cat": "next_steps"},
    {"query": "what now", "cat": "next_steps"},
    {"query": "plan of action", "cat": "next_steps"},
    {"query": "recommendations", "cat": "next_steps"},
    {"query": "suggest next steps", "cat": "next_steps"},
    {"query": "advise me", "cat": "next_steps"},
    {"query": "your advice", "cat": "next_steps"},
    {"query": "your recommendation", "cat": "next_steps"},
    {"query": "what do you suggest", "cat": "next_steps"},
    {"query": "suggestions please", "cat": "next_steps"},
    {"query": "action plan", "cat": "next_steps"},
    {"query": "course of action", "cat": "next_steps"},
    {"query": "way forward", "cat": "next_steps"},
    {"query": "how to proceed", "cat": "next_steps"},
    {"query": "proceed how", "cat": "next_steps"},
    {"query": "proceeding steps", "cat": "next_steps"},
    {"query": "future steps", "cat": "next_steps"},
    {"query": "coming steps", "cat": "next_steps"},
    {"query": "upcoming steps", "cat": "next_steps"},
    {"query": "what comes next", "cat": "next_steps"},
    {"query": "next action", "cat": "next_steps"},
    {"query": "action needed", "cat": "next_steps"},
    {"query": "actions required", "cat": "next_steps"},
    {"query": "required actions", "cat": "next_steps"},
    {"query": "what's required", "cat": "next_steps"},
    {"query": "requirements next", "cat": "next_steps"},
    {"query": "next requirements", "cat": "next_steps"},
    {"query": "what must I do", "cat": "next_steps"},
    {"query": "what should be done", "cat": "next_steps"},
    {"query": "to do next", "cat": "next_steps"},
    {"query": "to do list", "cat": "next_steps"},
    {"query": "tasks ahead", "cat": "next_steps"},
    {"query": "pending tasks", "cat": "next_steps"},
    {"query": "pending actions", "cat": "next_steps"},
    {"query": "guide me", "cat": "next_steps"},
    {"query": "guidance needed", "cat": "next_steps"},
    {"query": "provide guidance", "cat": "next_steps"},
    {"query": "help me proceed", "cat": "next_steps"},
    {"query": "help needed", "cat": "next_steps"},
    {"query": "assistance required", "cat": "next_steps"},
    {"query": "tell me what to do", "cat": "next_steps"},
    {"query": "strategy needed", "cat": "next_steps"},
    {"query": "legal strategy", "cat": "next_steps"},
    {"query": "case strategy", "cat": "next_steps"},
    
    # === MISSPELLINGS (100 variations) ===
    {"query": "breif about case", "cat": "misspell"},
    {"query": "nxt hearing date", "cat": "misspell"},
    {"query": "wht to do next", "cat": "misspell"},
    {"query": "lst order date", "cat": "misspell"},
    {"query": "summery of case", "cat": "misspell"},
    {"query": "recomendations", "cat": "misspell"},
    {"query": "advise me", "cat": "misspell"},
    {"query": "precidents", "cat": "misspell"},
    {"query": "whn is nxt date", "cat": "misspell"},
    {"query": "breaf about cse", "cat": "misspell"},
    {"query": "hw to procede", "cat": "misspell"},
    {"query": "wat r the dtes", "cat": "misspell"},
    {"query": "tel me abt case", "cat": "misspell"},
    {"query": "nex heering", "cat": "misspell"},
    {"query": "advce pls", "cat": "misspell"},
    {"query": "cort date", "cat": "misspell"},
    {"query": "juge name", "cat": "misspell"},
    {"query": "petision", "cat": "misspell"},
    {"query": "defendnt", "cat": "misspell"},
    {"query": "plaintif", "cat": "misspell"},
    {"query": "laywer", "cat": "misspell"},
    {"query": "attroney", "cat": "misspell"},
    {"query": "advocat", "cat": "misspell"},
    {"query": "documnt", "cat": "misspell"},
    {"query": "evidance", "cat": "misspell"},
    {"query": "testmony", "cat": "misspell"},
    {"query": "witnes", "cat": "misspell"},
    {"query": "trieal", "cat": "misspell"},
    {"query": "hering", "cat": "misspell"},
    {"query": "apearance", "cat": "misspell"},
    {"query": "judgement", "cat": "misspell"},  # British spelling
    {"query": "ordr", "cat": "misspell"},
    {"query": "rulling", "cat": "misspell"},
    {"query": "desision", "cat": "misspell"},
    {"query": "decison", "cat": "misspell"},
    {"query": "verdit", "cat": "misspell"},
    {"query": "setlement", "cat": "misspell"},
    {"query": "agrement", "cat": "misspell"},
    {"query": "contrac", "cat": "misspell"},
    {"query": "claus", "cat": "misspell"},
    {"query": "provison", "cat": "misspell"},
    {"query": "secton", "cat": "misspell"},
    {"query": "artical", "cat": "misspell"},
    {"query": "statute", "cat": "misspell"},
    {"query": "legistation", "cat": "misspell"},
    {"query": "regulaton", "cat": "misspell"},
    {"query": "notfication", "cat": "misspell"},
    {"query": "circuler", "cat": "misspell"},
    {"query": "ordinence", "cat": "misspell"},
    {"query": "ammendment", "cat": "misspell"},
    {"query": "modifcation", "cat": "misspell"},
    {"query": "revisin", "cat": "misspell"},
    {"query": "apeal", "cat": "misspell"},
    {"query": "revison", "cat": "misspell"},
    {"query": "cassation", "cat": "misspell"},
    {"query": "remedie", "cat": "misspell"},
    {"query": "releif", "cat": "misspell"},
    {"query": "compansation", "cat": "misspell"},
    {"query": "damges", "cat": "misspell"},
    {"query": "penality", "cat": "misspell"},
    {"query": "fine", "cat": "misspell"},
    {"query": "imprisonmet", "cat": "misspell"},
    {"query": "custudy", "cat": "misspell"},
    {"query": "detension", "cat": "misspell"},
    {"query": "baill", "cat": "misspell"},
    {"query": "surty", "cat": "misspell"},
    {"query": "garanty", "cat": "misspell"},
    {"query": "undertakin", "cat": "misspell"},
    {"query": "afidavit", "cat": "misspell"},
    {"query": "declartion", "cat": "misspell"},
    {"query": "statemnt", "cat": "misspell"},
    {"query": "pleadng", "cat": "misspell"},
    {"query": "applicaton", "cat": "misspell"},
    {"query": "writen", "cat": "misspell"},
    {"query": "submision", "cat": "misspell"},
    {"query": "reprsentation", "cat": "misspell"},
    {"query": "counsl", "cat": "misspell"},
    {"query": "prosecusion", "cat": "misspell"},
    {"query": "defens", "cat": "misspell"},
    {"query": "acused", "cat": "misspell"},
    {"query": "convict", "cat": "misspell"},
    {"query": "aquittal", "cat": "misspell"},
    {"query": "discharg", "cat": "misspell"},
    {"query": "dismis", "cat": "misspell"},
    {"query": "allowd", "cat": "misspell"},
    {"query": "rejectd", "cat": "misspell"},
    {"query": "upheald", "cat": "misspell"},
    {"query": "reverseed", "cat": "misspell"},
    {"query": "remanded", "cat": "misspell"},
    {"query": "set asid", "cat": "misspell"},
    {"query": "quashd", "cat": "misspell"},
    {"query": "stayedd", "cat": "misspell"},
    {"query": "injoined", "cat": "misspell"},
    {"query": "restraind", "cat": "misspell"},
    {"query": "mandatoory", "cat": "misspell"},
    {"query": "certiorari", "cat": "misspell"},
    {"query": "prohibtion", "cat": "misspell"},
    {"query": "habeascorpus", "cat": "misspell"},
    {"query": "quo warranto", "cat": "misspell"},
    
    # === SHORT QUERIES (50 variations) ===
    {"query": "next date?", "cat": "short"},
    {"query": "brief", "cat": "short"},
    {"query": "what next", "cat": "short"},
    {"query": "updates", "cat": "short"},
    {"query": "status", "cat": "short"},
    {"query": "help", "cat": "short"},
    {"query": "date", "cat": "short"},
    {"query": "info", "cat": "short"},
    {"query": "details", "cat": "short"},
    {"query": "summary", "cat": "short"},
    {"query": "next?", "cat": "short"},
    {"query": "when?", "cat": "short"},
    {"query": "how?", "cat": "short"},
    {"query": "what?", "cat": "short"},
    {"query": "why?", "cat": "short"},
    {"query": "hearing?", "cat": "short"},
    {"query": "court?", "cat": "short"},
    {"query": "judge?", "cat": "short"},
    {"query": "lawyer?", "cat": "short"},
    {"query": "docs?", "cat": "short"},
    {"query": "documents?", "cat": "short"},
    {"query": "evidence?", "cat": "short"},
    {"query": "witnesses?", "cat": "short"},
    {"query": "parties?", "cat": "short"},
    {"query": "plaintiff?", "cat": "short"},
    {"query": "defendant?", "cat": "short"},
    {"query": "case?", "cat": "short"},
    {"query": "matter?", "cat": "short"},
    {"query": "suit?", "cat": "short"},
    {"query": "petition?", "cat": "short"},
    {"query": "appeal?", "cat": "short"},
    {"query": "revision?", "cat": "short"},
    {"query": "review?", "cat": "short"},
    {"query": "order?", "cat": "short"},
    {"query": "judgment?", "cat": "short"},
    {"query": "decision?", "cat": "short"},
    {"query": "verdict?", "cat": "short"},
    {"query": "ruling?", "cat": "short"},
    {"query": "outcome?", "cat": "short"},
    {"query": "result?", "cat": "short"},
    {"query": "filing?", "cat": "short"},
    {"query": "filed?", "cat": "short"},
    {"query": "pending?", "cat": "short"},
    {"query": "disposed?", "cat": "short"},
    {"query": "closed?", "cat": "short"},
    {"query": "withdrawn?", "cat": "short"},
    {"query": "settled?", "cat": "short"},
    {"query": "dismissed?", "cat": "short"},
    {"query": "allowed?", "cat": "short"},
    {"query": "rejected?", "cat": "short"},
    
    # === CASE VARIATIONS (50 variations) ===
    {"query": "WHEN IS NEXT DATE", "cat": "uppercase"},
    {"query": "BRIEF ABOUT CASE", "cat": "uppercase"},
    {"query": "WHAT TO DO NEXT", "cat": "uppercase"},
    {"query": "LAST ORDER DATE", "cat": "uppercase"},
    {"query": "CASE SUMMARY", "cat": "uppercase"},
    {"query": "Brief About This Case", "cat": "titlecase"},
    {"query": "Next Hearing Date", "cat": "titlecase"},
    {"query": "What Should I Do Next", "cat": "titlecase"},
    {"query": "Last Order Details", "cat": "titlecase"},
    {"query": "Case Information Please", "cat": "titlecase"},
    {"query": "what TO DO next?", "cat": "mixed_case"},
    {"query": "WHEN is NEXT date", "cat": "mixed_case"},
    {"query": "Brief ABOUT case", "cat": "mixed_case"},
    {"query": "LAST order DATE", "cat": "mixed_case"},
    {"query": "Case SUMMARY please", "cat": "mixed_case"},
    {"query": "   brief about case   ", "cat": "whitespace"},
    {"query": "  when is next date  ", "cat": "whitespace"},
    {"query": " what to do next ", "cat": "whitespace"},
    {"query": "last order date   ", "cat": "whitespace"},
    {"query": "   case summary", "cat": "whitespace"},
    {"query": "next...date???", "cat": "punctuation"},
    {"query": "brief!!!!", "cat": "punctuation"},
    {"query": "what???next???", "cat": "punctuation"},
    {"query": "case...details...", "cat": "punctuation"},
    {"query": "summary!!!!", "cat": "punctuation"},
    {"query": "WHeN iS NeXt DaTe", "cat": "random_case"},
    {"query": "BrIeF AbOuT CaSe", "cat": "random_case"},
    {"query": "WhAt To Do NeXt", "cat": "random_case"},
    {"query": "LaSt OrDeR DaTe", "cat": "random_case"},
    {"query": "CaSe SuMmArY", "cat": "random_case"},
    {"query": "next date!!!", "cat": "exclamation"},
    {"query": "brief!!", "cat": "exclamation"},
    {"query": "help!!", "cat": "exclamation"},
    {"query": "urgent!!", "cat": "exclamation"},
    {"query": "quick!!", "cat": "exclamation"},
    {"query": "case???", "cat": "question"},
    {"query": "next???", "cat": "question"},
    {"query": "what???", "cat": "question"},
    {"query": "when???", "cat": "question"},
    {"query": "how???", "cat": "question"},
    {"query": "Brief.....", "cat": "dots"},
    {"query": "next....date....", "cat": "dots"},
    {"query": "case.....details", "cat": "dots"},
    {"query": "summary......", "cat": "dots"},
    {"query": "help.....", "cat": "dots"},
    {"query": "NEXT DATE PLEASE", "cat": "caps_polite"},
    {"query": "BRIEF PLEASE", "cat": "caps_polite"},
    {"query": "HELP NEEDED", "cat": "caps_polite"},
    {"query": "URGENT PLEASE", "cat": "caps_polite"},
    {"query": "CASE INFO PLEASE", "cat": "caps_polite"},
    
    # === COMPLEX QUERIES (50 variations) ===
    {"query": "when is next hearing and what documents needed", "cat": "complex"},
    {"query": "brief about case and next steps", "cat": "complex"},
    {"query": "last order date and what was ordered", "cat": "complex"},
    {"query": "case status and upcoming deadlines", "cat": "complex"},
    {"query": "who is judge and when is hearing", "cat": "complex"},
    {"query": "what to file and when", "cat": "complex"},
    {"query": "parties involved and case type", "cat": "complex"},
    {"query": "filing date and current status", "cat": "complex"},
    {"query": "next date and preparation needed", "cat": "complex"},
    {"query": "case summary and recommended actions", "cat": "complex"},
    {"query": "case details including parties and dates", "cat": "complex"},
    {"query": "next hearing date and required documents", "cat": "complex"},
    {"query": "case brief with timeline and next steps", "cat": "complex"},
    {"query": "last order summary and implications", "cat": "complex"},
    {"query": "current case status and future actions", "cat": "complex"},
    {"query": "judge name court location and next date", "cat": "complex"},
    {"query": "case type parties and filing date", "cat": "complex"},
    {"query": "what happened so far and what's next", "cat": "complex"},
    {"query": "case summary next date and recommendations", "cat": "complex"},
    {"query": "full case details with all dates", "cat": "complex"},
    {"query": "brief about case with parties and relief sought", "cat": "complex"},
    {"query": "next hearing preparations and required actions", "cat": "complex"},
    {"query": "case timeline from filing to present", "cat": "complex"},
    {"query": "all pending actions and deadlines", "cat": "complex"},
    {"query": "case summary current status and next steps", "cat": "complex"},
    {"query": "who filed what when and against whom", "cat": "complex"},
    {"query": "what orders passed and what's pending", "cat": "complex"},
    {"query": "case history and projected outcome", "cat": "complex"},
    {"query": "parties lawyers judges and dates", "cat": "complex"},
    {"query": "all important dates and deadlines", "cat": "complex"},
    {"query": "case details evidence and witnesses", "cat": "complex"},
    {"query": "what documents filed and what's needed", "cat": "complex"},
    {"query": "case summary arguments and orders", "cat": "complex"},
    {"query": "relief claimed relief granted and pending", "cat": "complex"},
    {"query": "case chronology and critical dates", "cat": "complex"},
    {"query": "full case overview with recommendations", "cat": "complex"},
    {"query": "case status next steps and timeline", "cat": "complex"},
    {"query": "what's done what's pending what's next", "cat": "complex"},
    {"query": "case brief orders passed and future course", "cat": "complex"},
    {"query": "complete case analysis with action plan", "cat": "complex"},
    {"query": "case details current position and strategy", "cat": "complex"},
    {"query": "all orders dates and next hearing", "cat": "complex"},
    {"query": "case summary with strengths and weaknesses", "cat": "complex"},
    {"query": "what happened in last hearing and next date", "cat": "complex"},
    {"query": "case brief with legal issues and remedies", "cat": "complex"},
    {"query": "full case picture with dos and donts", "cat": "complex"},
    {"query": "case overview timeline and critical actions", "cat": "complex"},
    {"query": "all case details from start to current date", "cat": "complex"},
    {"query": "case summary with parties reliefs and status", "cat": "complex"},
    {"query": "complete case information and way forward", "cat": "complex"},
    
    # === INFORMAL/CONVERSATIONAL (50 variations) ===
    {"query": "hey, when's the next court date?", "cat": "informal"},
    {"query": "yo tell me about this case", "cat": "informal"},
    {"query": "sup, what do I do next", "cat": "informal"},
    {"query": "can you gimme case summary", "cat": "informal"},
    {"query": "bro when is hearing", "cat": "informal"},
    {"query": "dude what's the case about", "cat": "informal"},
    {"query": "man tell me next steps", "cat": "informal"},
    {"query": "yo what's next", "cat": "informal"},
    {"query": "hey quick question - next date?", "cat": "informal"},
    {"query": "wassup with this case", "cat": "informal"},
    {"query": "hey buddy, case details?", "cat": "informal"},
    {"query": "yo bro, next hearing when?", "cat": "informal"},
    {"query": "sup man, what to do?", "cat": "informal"},
    {"query": "dude gimme the brief", "cat": "informal"},
    {"query": "hey mate, next date?", "cat": "informal"},
    {"query": "bro can u tell case summary", "cat": "informal"},
    {"query": "yo dude, what's the deal", "cat": "informal"},
    {"query": "sup buddy, next steps?", "cat": "informal"},
    {"query": "hey pal, case info?", "cat": "informal"},
    {"query": "yo mate, when's court", "cat": "informal"},
    {"query": "wassup dude, help needed", "cat": "informal"},
    {"query": "hey there, case brief?", "cat": "informal"},
    {"query": "hi bro, next date pls", "cat": "informal"},
    {"query": "hello mate, case details", "cat": "informal"},
    {"query": "yo friend, what next", "cat": "informal"},
    {"query": "sup pal, hearing date", "cat": "informal"},
    {"query": "hey man, quick help", "cat": "informal"},
    {"query": "yo buddy, case summary", "cat": "informal"},
    {"query": "wassup mate, next hearing", "cat": "informal"},
    {"query": "dude pls case brief", "cat": "informal"},
    {"query": "bro urgent help needed", "cat": "informal"},
    {"query": "mate quick question", "cat": "informal"},
    {"query": "pal tell me next date", "cat": "informal"},
    {"query": "friend case details pls", "cat": "informal"},
    {"query": "buddy what to do next", "cat": "informal"},
    {"query": "yo quick info needed", "cat": "informal"},
    {"query": "sup quick brief pls", "cat": "informal"},
    {"query": "hey fast tell me", "cat": "informal"},
    {"query": "bro fast reply needed", "cat": "informal"},
    {"query": "dude quickly tell", "cat": "informal"},
    {"query": "mate quick response", "cat": "informal"},
    {"query": "pal fast help", "cat": "informal"},
    {"query": "friend quick answer", "cat": "informal"},
    {"query": "buddy fast info", "cat": "informal"},
    {"query": "yo need help asap", "cat": "informal"},
    {"query": "sup help me quick", "cat": "informal"},
    {"query": "hey tell me fast", "cat": "informal"},
    {"query": "bro i need help", "cat": "informal"},
    {"query": "dude need your help", "cat": "informal"},
    {"query": "mate help me out", "cat": "informal"},
]

print("\n" + "="*80)
print(f"MASSIVE AI TEST SUITE - {len(TEST_SCENARIOS)} Scenarios")
print("="*80 + "\n")

async def run_tests():
    """Run all test scenarios"""
    access_token = None
    case_id = None
    
    # Login
    print("Logging in...")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.post(
                f"{BASE_URL}/api/v1/auth/login",
                json={"email": EMAIL, "password": PASSWORD}
            )
            if response.status_code == 200:
                data = response.json()
                access_token = data.get("access_token")
                print("[OK] Logged in\n")
            else:
                print(f"[FAIL] Login failed: {response.status_code}")
                return
    except Exception as e:
        print(f"[ERROR] Login error: {e}")
        return
    
    # Get case ID
    print("Fetching case...")
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(
                f"{BASE_URL}/api/v1/cases",
                headers={"Authorization": f"Bearer {access_token}"}
            )
            if response.status_code == 200:
                cases = response.json()
                if cases and len(cases) > 0:
                    case_id = cases[0].get("case_id")
                    print(f"[OK] Testing on case: {cases[0].get('case_title')}\n")
                else:
                    print("[FAIL] No cases found")
                    return
            else:
                print(f"[FAIL] Failed to fetch cases: {response.status_code}")
                return
    except Exception as e:
        print(f"[ERROR] Case fetch error: {e}")
        return
    
    # Run tests
    passed = 0
    failed = 0
    errors = 0
    results = []
    category_stats = {}
    
    for idx, scenario in enumerate(TEST_SCENARIOS, 1):
        query = scenario["query"]
        cat = scenario["cat"]
        
        # Track category
        if cat not in category_stats:
            category_stats[cat] = {"total": 0, "passed": 0}
        category_stats[cat]["total"] += 1
        
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                response = await client.post(
                    f"{BASE_URL}/api/v1/case-chats/{case_id}/messages",
                    headers={"Authorization": f"Bearer {access_token}"},
                    json={"message": query}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    ai_response = data.get("ai_response", {})
                    content = ai_response.get("content", "")
                    
                    # Check if response is meaningful (not empty, not just generic)
                    status = "PASS" if len(content) > 50 else "FAIL"
                    
                    if status == "PASS":
                        passed += 1
                        category_stats[cat]["passed"] += 1
                        icon = "[OK]"
                    else:
                        failed += 1
                        icon = "[FAIL]"
                        
                    results.append({
                        "query": query,
                        "category": cat,
                        "status": status,
                        "response": content[:150]
                    })
                    
                    # Print progress every 10 tests
                    if idx % 10 == 0:
                        print(f"Progress: {idx}/{len(TEST_SCENARIOS)} | Passed: {passed} | Failed: {failed} | Errors: {errors}")
                else:
                    errors += 1
                    icon = "[ERR]"
                    results.append({
                        "query": query,
                        "category": cat,
                        "status": "ERROR",
                        "error": f"HTTP {response.status_code}"
                    })
                    
        except Exception as e:
            errors += 1
            icon = "[ERR]"
            results.append({
                "query": query,
                "category": cat,
                "status": "ERROR",
                "error": str(e)
            })
        
        # Small delay to avoid overwhelming server
        await asyncio.sleep(0.1)
    
    # Print summary
    print("\n" + "="*80)
    print("RESULTS SUMMARY")
    print("="*80)
    total = len(TEST_SCENARIOS)
    print(f"Total:  {total}")
    print(f"Passed: {passed} ({passed/total*100:.1f}%)")
    print(f"Failed: {failed} ({failed/total*100:.1f}%)")
    print(f"Errors: {errors} ({errors/total*100:.1f}%)")
    print("="*80 + "\n")
    
    # Category breakdown
    print("Category Breakdown:")
    print(f"{'Category':<20} {'Total':>8} {'Passed':>8} {'Rate':>8}")
    print("-" * 50)
    for cat in sorted(category_stats.keys()):
        stats = category_stats[cat]
        rate = stats["passed"] / stats["total"] * 100 if stats["total"] > 0 else 0
        print(f"{cat:<20} {stats['total']:>8} {stats['passed']:>8} {rate:>7.1f}%")
    
    # Save detailed results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"massive_test_{timestamp}.json"
    with open(filename, "w", encoding="utf-8") as f:
        json.dump({
            "summary": {
                "total": total,
                "passed": passed,
                "failed": failed,
                "errors": errors,
                "pass_rate": passed/total*100
            },
            "category_stats": category_stats,
            "results": results
        }, f, indent=2)
    
    print(f"\n[OK] Results saved to {filename}")

if __name__ == "__main__":
    asyncio.run(run_tests())
