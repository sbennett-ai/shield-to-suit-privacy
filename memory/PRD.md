# Public Safety Job Finder — PRD

## Overview
A React Native Expo mobile app that helps law enforcement and public safety professionals discover $100K+ jobs, upload and AI-scan their credentials, and generate ATS-tailored resumes & cover letters.

## Core Features
- JWT authentication (signup/login) — single seeded admin/owner with edit privileges
- Upload transcripts, certifications, training papers (PDF/image/text)
- AI document scan via Gemini (extracts skills, education, certifications into profile)
- Editable profile (name, contact, headline, summary, skills, education, experience, certifications, LinkedIn)
- $100K+ public safety jobs list with detail screen and external Apply link
- AI-generated tailored resume + cover letter per job (ATS optimized)
- Print and share-as-PDF for any generated document
- Edit generated documents in-app
- Admin can edit/create/delete job listings

## Stack
- Backend: FastAPI + MongoDB + emergentintegrations (Gemini 2.5 Flash) + JWT/bcrypt
- Frontend: Expo SDK 54, Expo Router, expo-print, expo-document-picker, AsyncStorage

## Seeded Data
- 12 sample $100K+ public safety jobs (LAPD, FBI, DEA, Secret Service, FDNY, etc.)
- Admin: admin@publicsafety.app / Admin@2026
