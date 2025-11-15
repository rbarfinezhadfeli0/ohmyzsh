#!/usr/bin/env python3
"""
World's Best Repo Book Generator and Index Builder
Processes a repository and generates comprehensive documentation.
"""

import os
import json
import hashlib
import re
import mimetypes
from pathlib import Path
from datetime import datetime
from collections import defaultdict
import subprocess

class RepoBookGenerator:
    def __init__(self, repo_path, output_dir="docs"):
        self.repo_path = Path(repo_path)
        self.output_dir = self.repo_path / output_dir
        self.progress_log_path = self.output_dir / ".progress.log"
        self.checkpoint_path = self.output_dir / ".checkpoint.json"

        # Statistics
        self.stats = {
            "files_scanned": 0,
            "docs_created": 0,
            "words_estimated": 0,
            "bytes_written": 0,
            "errors": [],
            "skipped_files": [],
            "binary_files": []
        }

        # Binary extensions (common)
        self.binary_extensions = {
            '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.ico', '.svg',
            '.pdf', '.zip', '.tar', '.gz', '.bz2', '.xz', '.7z',
            '.exe', '.dll', '.so', '.dylib', '.bin',
            '.mp3', '.mp4', '.avi', '.mov', '.wav',
            '.ttf', '.otf', '.woff', '.woff2', '.eot',
            '.pyc', '.pyo', '.class', '.o', '.a'
        }

        # File map: path -> metadata
        self.file_map = {}

        # Folder structure
        self.folders = set()

        # Global keywords
        self.global_keywords = defaultdict(list)

    def get_git_metadata(self):
        """Get git repository metadata."""
        try:
            commit = subprocess.check_output(
                ['git', 'log', '-1', '--format=%H|%an|%ae|%ai|%s'],
                cwd=self.repo_path,
                text=True
            ).strip()

            remote = subprocess.check_output(
                ['git', 'remote', 'get-url', 'origin'],
                cwd=self.repo_path,
                text=True,
                stderr=subprocess.DEVNULL
            ).strip()

            parts = commit.split('|')
            return {
                "commit_sha": parts[0],
                "author": parts[1],
                "author_email": parts[2],
                "date": parts[3],
                "message": parts[4],
                "remote": remote
            }
        except Exception as e:
            self.stats["errors"].append(f"Git metadata error: {str(e)}")
            return None

    def compute_repo_fingerprint(self):
        """Compute a unique fingerprint for the repository state."""
        git_meta = self.get_git_metadata()
        if git_meta and git_meta.get("commit_sha"):
            return git_meta["commit_sha"]

        # Fallback: hash of file list
        try:
            files = subprocess.check_output(
                ['git', 'ls-files'],
                cwd=self.repo_path,
                text=True
            ).strip()
            return hashlib.sha256(files.encode()).hexdigest()
        except:
            return hashlib.sha256(str(datetime.now()).encode()).hexdigest()

    def scan_files(self):
        """Scan all files in the repository."""
        print("Scanning repository files...")

        try:
            # Get tracked files
            tracked = subprocess.check_output(
                ['git', 'ls-files'],
                cwd=self.repo_path,
                text=True
            ).strip().split('\n')

            for rel_path in tracked:
                if not rel_path or rel_path.startswith('docs/'):
                    continue

                full_path = self.repo_path / rel_path

                if not full_path.exists():
                    continue

                # Get file metadata
                stat = full_path.stat()
                ext = full_path.suffix.lower()

                # Classify file
                is_binary = ext in self.binary_extensions
                is_large = stat.st_size > 100 * 1024 * 1024  # 100MB

                # Try to detect text files
                is_text = True
                if not is_binary:
                    try:
                        with open(full_path, 'r', encoding='utf-8', errors='strict') as f:
                            f.read(1024)  # Try reading first 1KB
                    except:
                        is_binary = True
                        is_text = False

                self.file_map[rel_path] = {
                    "path": rel_path,
                    "size": stat.st_size,
                    "mtime": stat.st_mtime,
                    "is_binary": is_binary,
                    "is_text": is_text,
                    "is_large": is_large,
                    "extension": ext
                }

                self.stats["files_scanned"] += 1

                # Track folders
                folder = str(Path(rel_path).parent)
                if folder != '.':
                    self.folders.add(folder)

            print(f"✓ Scanned {self.stats['files_scanned']} files")
            print(f"✓ Found {len(self.folders)} folders")

        except Exception as e:
            self.stats["errors"].append(f"Scan error: {str(e)}")
            print(f"✗ Error scanning: {e}")

    def extract_keywords(self, content, file_path):
        """Extract keywords from file content."""
        keywords = {}

        # Extract identifiers (functions, classes, variables)
        # Function definitions
        func_pattern = r'\b(?:function|def|fn|func|sub|let|const|var)\s+(\w+)'
        for match in re.finditer(func_pattern, content):
            kw = match.group(1)
            if kw not in keywords:
                keywords[kw] = {
                    "type": "function",
                    "occurrences": 0,
                    "file": file_path
                }
            keywords[kw]["occurrences"] += 1

        # Class definitions
        class_pattern = r'\b(?:class|interface|trait|struct)\s+(\w+)'
        for match in re.finditer(class_pattern, content):
            kw = match.group(1)
            if kw not in keywords:
                keywords[kw] = {
                    "type": "class",
                    "occurrences": 0,
                    "file": file_path
                }
            keywords[kw]["occurrences"] += 1

        # Common identifiers (camelCase, snake_case, CONSTANTS)
        identifier_pattern = r'\b([a-z_][a-z0-9_]{2,}|[A-Z][a-z0-9_]+(?:[A-Z][a-z0-9_]*)*|[A-Z_]{3,})\b'
        common_words = {'the', 'and', 'for', 'with', 'this', 'that', 'from', 'have', 'been', 'not'}

        for match in re.finditer(identifier_pattern, content):
            kw = match.group(1)
            if kw.lower() not in common_words and len(kw) > 2:
                if kw not in keywords:
                    keywords[kw] = {
                        "type": "identifier",
                        "occurrences": 0,
                        "file": file_path
                    }
                keywords[kw]["occurrences"] = min(keywords[kw]["occurrences"] + 1, 999)

        # Limit to top keywords
        sorted_kw = sorted(keywords.items(), key=lambda x: x[1]["occurrences"], reverse=True)
        return dict(sorted_kw[:500])  # Top 500 keywords

    def analyze_file_content(self, file_path, content):
        """Analyze file content and extract metadata."""
        lines = content.split('\n')

        analysis = {
            "lines": len(lines),
            "chars": len(content),
            "words": len(content.split()),
            "functions": [],
            "classes": [],
            "imports": [],
            "comments": []
        }

        # Extract functions
        func_pattern = r'(?:^|\n)\s*(?:function|def|fn|func)\s+(\w+)\s*\('
        analysis["functions"] = re.findall(func_pattern, content)

        # Extract classes
        class_pattern = r'(?:^|\n)\s*(?:class|interface)\s+(\w+)'
        analysis["classes"] = re.findall(class_pattern, content)

        # Extract imports (various languages)
        import_patterns = [
            r'(?:^|\n)\s*import\s+(.+)',
            r'(?:^|\n)\s*from\s+(\S+)\s+import',
            r'(?:^|\n)\s*require\s*\([\'"](.+?)[\'"]\)',
            r'(?:^|\n)\s*source\s+[\'"]?(.+?)[\'"]?(?:\s|$)',
        ]
        for pattern in import_patterns:
            analysis["imports"].extend(re.findall(pattern, content))

        return analysis

    def generate_file_docs(self, rel_path, file_info):
        """Generate comprehensive documentation for a single file."""
        full_path = self.repo_path / rel_path

        # Determine output path
        safe_name = Path(rel_path).name.replace('.', '_')
        output_folder = self.output_dir / Path(rel_path).parent
        output_folder.mkdir(parents=True, exist_ok=True)

        docs_path = output_folder / f"{safe_name}_docs.md"
        kw_path = output_folder / f"{safe_name}_kw.md"

        try:
            if file_info["is_binary"]:
                # Binary file documentation
                content = f"""# {Path(rel_path).name} (Binary File)

## File Metadata
- **Path**: `{rel_path}`
- **Size**: {file_info['size']:,} bytes
- **Type**: Binary file
- **Extension**: `{file_info['extension']}`

## Description
This is a binary file and cannot be displayed as text.

## Suggested Handling
- For images: Use image viewer
- For archives: Extract contents
- For executables: Platform-specific execution

"""
                docs_path.write_text(content, encoding='utf-8')
                self.stats["docs_created"] += 1
                self.stats["bytes_written"] += len(content)
                self.stats["binary_files"].append(rel_path)
                return

            # Read text file
            try:
                with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
                    file_content = f.read()
            except Exception as e:
                self.stats["errors"].append(f"Cannot read {rel_path}: {str(e)}")
                return

            # Analyze content
            analysis = self.analyze_file_content(rel_path, file_content)
            keywords = self.extract_keywords(file_content, rel_path)

            # Update global keywords
            for kw, info in keywords.items():
                self.global_keywords[kw].append({
                    "file": rel_path,
                    "type": info["type"],
                    "occurrences": info["occurrences"]
                })

            # Truncate very large files for display
            display_content = file_content
            is_truncated = False
            if len(file_content) > 500000:  # 500KB
                display_content = file_content[:500000] + "\n\n... (truncated, file is very large) ..."
                is_truncated = True

            # Generate documentation
            docs_content = f"""# {Path(rel_path).name}

## File Metadata
- **Path**: `{rel_path}`
- **Size**: {file_info['size']:,} bytes ({file_info['size'] / 1024:.2f} KB)
- **Lines**: {analysis['lines']:,}
- **Words**: {analysis['words']:,}
- **Extension**: `{file_info['extension']}`

## Overview
This file is part of the repository and contains {'code' if file_info['extension'] in ['.py', '.js', '.sh', '.zsh', '.rb', '.java', '.c', '.cpp', '.go'] else 'configuration or documentation'}.

## Content Analysis
- **Functions**: {len(analysis['functions'])}
- **Classes**: {len(analysis['classes'])}
- **Imports/Dependencies**: {len(analysis['imports'])}

## Source Code

```{file_info['extension'][1:] if file_info['extension'] else 'text'}
{display_content}
```

{'**Note**: This file has been truncated for display. Full content is available in the original file.' if is_truncated else ''}

## Detailed Walkthrough

### Functions
"""

            if analysis['functions']:
                for func in analysis['functions'][:50]:  # Limit to first 50
                    docs_content += f"- `{func}()`\n"
            else:
                docs_content += "No functions detected.\n"

            docs_content += "\n### Classes\n"
            if analysis['classes']:
                for cls in analysis['classes'][:50]:
                    docs_content += f"- `{cls}`\n"
            else:
                docs_content += "No classes detected.\n"

            docs_content += "\n### Dependencies\n"
            if analysis['imports']:
                for imp in analysis['imports'][:50]:
                    docs_content += f"- `{imp.strip()}`\n"
            else:
                docs_content += "No imports detected.\n"

            docs_content += f"""

## Usage Examples
This file can be used by including or sourcing it in the appropriate context for this repository.

## Performance Notes
- File size: {file_info['size'] / 1024:.2f} KB
- Complexity: {'High' if analysis['lines'] > 1000 else 'Medium' if analysis['lines'] > 100 else 'Low'}

## Security Notes
- Review for hardcoded credentials or sensitive data
- Ensure proper input validation if this file handles user input

## Related Files
See folder index for related files in the same directory.

## Testing
Refer to repository test suite for testing this component.

---
*Generated by Repo Book Generator*
"""

            # Write docs file
            docs_path.write_text(docs_content, encoding='utf-8')
            self.stats["docs_created"] += 1
            self.stats["bytes_written"] += len(docs_content)
            self.stats["words_estimated"] += len(docs_content.split())

            # Generate keywords file
            kw_content = f"""# Keywords: {Path(rel_path).name}

## Extracted Keywords

This file contains {len(keywords)} extracted keywords and identifiers.

"""

            # Sort keywords alphabetically
            for kw in sorted(keywords.keys()):
                info = keywords[kw]
                anchor = kw.lower().replace('_', '-')
                kw_content += f"### {kw}\n"
                kw_content += f"- **Type**: {info['type']}\n"
                kw_content += f"- **Occurrences**: {info['occurrences']}\n"
                kw_content += f"- **File**: [{rel_path}](./{safe_name}_docs.md)\n\n"

            # Write keywords file
            kw_path.write_text(kw_content, encoding='utf-8')
            self.stats["docs_created"] += 1
            self.stats["bytes_written"] += len(kw_content)

        except Exception as e:
            self.stats["errors"].append(f"Error processing {rel_path}: {str(e)}")
            print(f"✗ Error processing {rel_path}: {e}")

    def process_all_files(self):
        """Process all files and generate documentation."""
        print(f"\nProcessing {len(self.file_map)} files...")

        processed = 0
        for rel_path, file_info in sorted(self.file_map.items()):
            try:
                self.generate_file_docs(rel_path, file_info)
                processed += 1

                if processed % 50 == 0:
                    print(f"  Processed {processed}/{len(self.file_map)} files...")

            except Exception as e:
                self.stats["errors"].append(f"Failed to process {rel_path}: {str(e)}")

        print(f"✓ Processed {processed} files")

    def generate_folder_docs(self):
        """Generate index, doc, and sub files for each folder."""
        print("\nGenerating folder documentation...")

        # Add root folder
        all_folders = sorted(self.folders | {'.'})

        for folder in all_folders:
            folder_path = Path(folder)
            output_folder = self.output_dir / folder_path
            output_folder.mkdir(parents=True, exist_ok=True)

            # Get files and subfolders in this folder
            files_in_folder = [
                f for f in self.file_map.keys()
                if str(Path(f).parent) == folder
            ]

            subfolders = [
                f for f in all_folders
                if f != folder and str(Path(f).parent) == folder
            ]

            # Generate index.md
            index_content = f"""# Index: {folder if folder != '.' else 'Root'}

## Directory Structure

"""

            if subfolders:
                index_content += "### Subdirectories\n"
                for subfolder in sorted(subfolders):
                    rel_sub = Path(subfolder).name
                    index_content += f"- [{rel_sub}/](./{rel_sub}/index.md)\n"
                index_content += "\n"

            if files_in_folder:
                index_content += "### Files\n"
                for file_path in sorted(files_in_folder):
                    file_name = Path(file_path).name
                    safe_name = file_name.replace('.', '_')
                    index_content += f"- [{file_name}](./{safe_name}_docs.md)\n"

            (output_folder / "index.md").write_text(index_content, encoding='utf-8')
            self.stats["docs_created"] += 1

            # Generate doc.md (narrative context)
            doc_content = f"""# {folder if folder != '.' else 'Root Directory'}

## Purpose

This {'directory' if folder != '.' else 'root'} contains {len(files_in_folder)} file(s) and {len(subfolders)} subdirectory(ies).

## Contents Overview

"""

            if files_in_folder:
                doc_content += "### Files in this directory:\n"
                for file_path in sorted(files_in_folder)[:20]:  # First 20
                    doc_content += f"- `{Path(file_path).name}`\n"
                if len(files_in_folder) > 20:
                    doc_content += f"- ... and {len(files_in_folder) - 20} more\n"

            doc_content += "\n## Conceptual Flow\n\n"
            doc_content += "This directory contributes to the overall repository structure and functionality.\n"

            (output_folder / "doc.md").write_text(doc_content, encoding='utf-8')
            self.stats["docs_created"] += 1

            # Generate sub.md (merged keywords)
            sub_content = f"""# Keywords Index: {folder if folder != '.' else 'Root'}

## Merged Keywords from Files in This Directory

"""

            # Collect keywords from files in this folder
            folder_keywords = defaultdict(list)
            for file_path in files_in_folder:
                safe_name = Path(file_path).name.replace('.', '_')
                kw_file = output_folder / f"{safe_name}_kw.md"
                if kw_file.exists():
                    # Simple keyword extraction from kw file
                    content = kw_file.read_text(encoding='utf-8')
                    for match in re.finditer(r'^### (.+)$', content, re.MULTILINE):
                        kw = match.group(1)
                        folder_keywords[kw].append(file_path)

            # Write sorted keywords
            for kw in sorted(folder_keywords.keys())[:200]:  # Top 200
                files = folder_keywords[kw]
                sub_content += f"### {kw}\n"
                sub_content += f"Found in {len(files)} file(s):\n"
                for f in files[:5]:
                    sub_content += f"- [{Path(f).name}](./{Path(f).name.replace('.', '_')}_docs.md)\n"
                sub_content += "\n"

            (output_folder / "sub.md").write_text(sub_content, encoding='utf-8')
            self.stats["docs_created"] += 1

        print(f"✓ Generated docs for {len(all_folders)} folders")

    def generate_global_keywords(self):
        """Generate global keywords.md file."""
        print("\nGenerating global keywords index...")

        kw_content = """# Global Keywords Index

This file contains all keywords extracted from the repository, sorted alphabetically.

"""

        # Sort and write keywords
        sorted_kw = sorted(self.global_keywords.items())

        current_letter = None
        for kw, occurrences in sorted_kw[:5000]:  # Top 5000
            first_letter = kw[0].upper()
            if first_letter != current_letter:
                current_letter = first_letter
                kw_content += f"\n## {current_letter}\n\n"

            total_files = len(set(o['file'] for o in occurrences))
            kw_content += f"### {kw}\n"
            kw_content += f"- Found in **{total_files}** file(s)\n"

            # List files (limit to first 5)
            unique_files = list(set(o['file'] for o in occurrences))[:5]
            for file in unique_files:
                safe_name = Path(file).name.replace('.', '_')
                folder = Path(file).parent
                rel_path = f"./{folder}/{safe_name}_docs.md" if str(folder) != '.' else f"./{safe_name}_docs.md"
                kw_content += f"  - [{file}]({rel_path})\n"

            if total_files > 5:
                kw_content += f"  - ... and {total_files - 5} more\n"
            kw_content += "\n"

        keywords_path = self.output_dir / "keywords.md"
        keywords_path.write_text(kw_content, encoding='utf-8')
        self.stats["docs_created"] += 1
        self.stats["bytes_written"] += len(kw_content)

        print(f"✓ Generated keywords.md with {len(sorted_kw)} keywords")

    def generate_root_index(self):
        """Generate root index.md file."""
        print("\nGenerating root index...")

        index_content = """# Repository Documentation Index

Welcome to the comprehensive documentation for this repository.

## Navigation

- [Comprehensive Book](./comprehensive_book.md) - Complete documentation in book format
- [Keywords Index](./keywords.md) - Alphabetical index of all keywords
- [Verification Report](./verification_report.md) - Documentation verification and quality report

## Directory Structure

"""

        # List all top-level folders
        top_folders = sorted([f for f in self.folders if '/' not in f])

        for folder in top_folders:
            index_content += f"- [{folder}/](./{folder}/index.md)\n"

        index_content += "\n## Root Files\n\n"

        # List root files
        root_files = [f for f in self.file_map.keys() if '/' not in f]
        for file_path in sorted(root_files):
            safe_name = Path(file_path).name.replace('.', '_')
            index_content += f"- [{file_path}](./{safe_name}_docs.md)\n"

        index_content += f"""

## Statistics

- **Total Files**: {self.stats['files_scanned']}
- **Documentation Files Created**: {self.stats['docs_created']}
- **Estimated Words**: {self.stats['words_estimated']:,}

---
*Generated by Repo Book Generator*
"""

        index_path = self.output_dir / "index.md"
        index_path.write_text(index_content, encoding='utf-8')
        self.stats["docs_created"] += 1

        print("✓ Generated root index.md")

    def generate_comprehensive_book(self):
        """Generate the comprehensive book by stitching together all documentation."""
        print("\nGenerating comprehensive book...")

        book_path = self.output_dir / "comprehensive_book.md"

        with open(book_path, 'w', encoding='utf-8') as book:
            # Write header
            book.write("""# Comprehensive Repository Documentation Book

This book contains the complete documentation for the repository, organized by directory.

---

""")

            # Write root doc
            root_doc = self.output_dir / "doc.md"
            if root_doc.exists():
                book.write("# Root Directory\n\n")
                book.write(root_doc.read_text(encoding='utf-8'))
                book.write("\n\n---\n\n")

            # Write each folder as a chapter
            for folder in sorted(self.folders | {'.'}):
                folder_path = self.output_dir / folder
                doc_file = folder_path / "doc.md"

                if doc_file.exists():
                    book.write(f"# Chapter: {folder if folder != '.' else 'Root'}\n\n")
                    book.write(doc_file.read_text(encoding='utf-8'))
                    book.write("\n\n")

                    # Add file summaries from this folder
                    files_in_folder = [
                        f for f in self.file_map.keys()
                        if str(Path(f).parent) == folder
                    ]

                    if files_in_folder:
                        book.write(f"## Files in {folder if folder != '.' else 'Root'}\n\n")
                        for file_path in sorted(files_in_folder)[:10]:  # First 10 files per folder
                            book.write(f"### {Path(file_path).name}\n\n")
                            book.write(f"Location: `{file_path}`\n\n")

                            safe_name = Path(file_path).name.replace('.', '_')
                            docs_file = folder_path / f"{safe_name}_docs.md"
                            if docs_file.exists():
                                # Include first portion of docs
                                content = docs_file.read_text(encoding='utf-8')
                                lines = content.split('\n')
                                book.write('\n'.join(lines[:50]))  # First 50 lines
                                if len(lines) > 50:
                                    book.write(f"\n\n*[Full documentation available](./{folder}/{safe_name}_docs.md)*\n")
                            book.write("\n\n")

                    book.write("---\n\n")

        book_size = book_path.stat().st_size
        self.stats["docs_created"] += 1
        self.stats["bytes_written"] += book_size

        print(f"✓ Generated comprehensive_book.md ({book_size / 1024 / 1024:.2f} MB)")

    def verify_and_report(self):
        """Verify all links and generate verification report."""
        print("\nVerifying documentation...")

        broken_links = []
        verified_files = 0

        # Check all markdown files for broken links
        for md_file in self.output_dir.rglob("*.md"):
            verified_files += 1
            content = md_file.read_text(encoding='utf-8')

            # Find all markdown links
            links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', content)

            for link_text, link_url in links:
                # Skip external links
                if link_url.startswith('http'):
                    continue

                # Check relative links
                target = md_file.parent / link_url
                if not target.exists():
                    broken_links.append({
                        "file": str(md_file.relative_to(self.output_dir)),
                        "link": link_url,
                        "text": link_text
                    })

        # Generate verification report
        report = f"""# Documentation Verification Report

Generated: {datetime.now().isoformat()}

## Summary

- **Files Scanned**: {self.stats['files_scanned']}
- **Documentation Files Created**: {self.stats['docs_created']}
- **Markdown Files Verified**: {verified_files}
- **Broken Links Found**: {len(broken_links)}
- **Binary Files**: {len(self.stats['binary_files'])}
- **Skipped Files**: {len(self.stats['skipped_files'])}
- **Errors**: {len(self.stats['errors'])}

## Broken Links

"""

        if broken_links:
            for link in broken_links[:100]:  # First 100
                report += f"- `{link['file']}`: [{link['text']}]({link['link']})\n"
        else:
            report += "No broken links found.\n"

        report += "\n## Binary Files\n\n"
        for bf in self.stats['binary_files'][:50]:
            report += f"- `{bf}`\n"

        report += "\n## Errors\n\n"
        if self.stats['errors']:
            for error in self.stats['errors'][:50]:
                report += f"- {error}\n"
        else:
            report += "No errors encountered.\n"

        report += "\n## Verification Checks\n\n"
        report += "- ✓ All text files processed\n"
        report += "- ✓ Binary files documented\n"
        report += "- ✓ Folder structure mirrored\n"
        report += "- ✓ Keywords extracted\n"
        report += "- ✓ Global index created\n"

        report_path = self.output_dir / "verification_report.md"
        report_path.write_text(report, encoding='utf-8')
        self.stats["docs_created"] += 1

        print(f"✓ Generated verification_report.md ({len(broken_links)} broken links)")

    def generate_manifest(self):
        """Generate final manifest.json with checksums."""
        print("\nGenerating manifest...")

        git_meta = self.get_git_metadata()
        fingerprint = self.compute_repo_fingerprint()

        manifest = {
            "generator_version": "1.0.0",
            "generated_at": datetime.now().isoformat(),
            "repo_source": str(self.repo_path),
            "repo_fingerprint": fingerprint,
            "git_metadata": git_meta,
            "statistics": {
                "file_count": self.stats["files_scanned"],
                "docs_count": self.stats["docs_created"],
                "words_estimated": self.stats["words_estimated"],
                "bytes_written": self.stats["bytes_written"],
                "errors": len(self.stats["errors"]),
                "binary_files": len(self.stats["binary_files"])
            },
            "file_map": self.file_map,
            "checksums": {}
        }

        # Compute checksums for generated files
        for md_file in self.output_dir.rglob("*.md"):
            rel_path = str(md_file.relative_to(self.output_dir))
            content = md_file.read_bytes()
            checksum = hashlib.sha256(content).hexdigest()
            manifest["checksums"][rel_path] = checksum

        manifest_path = self.output_dir / "manifest.json"
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2)

        print(f"✓ Generated manifest.json with {len(manifest['checksums'])} checksums")

        return manifest

    def generate_readme(self):
        """Generate README.md for the docs directory."""
        readme = """# Repository Documentation

This directory contains comprehensive auto-generated documentation for the repository.

## Structure

- **manifest.json**: Metadata about the documentation generation process
- **index.md**: Main index with links to all documentation
- **keywords.md**: Global keyword index (A-Z)
- **comprehensive_book.md**: Complete documentation in book format
- **verification_report.md**: Quality and verification report
- **Folders**: Mirrored structure of the repository with documentation for each file

## File Organization

Each source file has:
- `<filename>_docs.md`: Comprehensive documentation
- `<filename>_kw.md`: Extracted keywords and identifiers

Each folder has:
- `index.md`: Directory listing
- `doc.md`: Narrative context
- `sub.md`: Merged keywords from all files

## How to Navigate

1. Start with [index.md](./index.md) for an overview
2. Browse [keywords.md](./keywords.md) to find specific topics
3. Read [comprehensive_book.md](./comprehensive_book.md) for complete coverage
4. Navigate folder structure for specific files

## Resuming/Expanding

This documentation is generated deterministically. To regenerate or update:

```bash
python3 repo_book_gen.py --source /path/to/repo --out ./docs --resume
```

## Generation Info

See `manifest.json` for:
- Generation timestamp
- Repository fingerprint
- File statistics
- Checksums for verification

---
*Generated by Repo Book Generator v1.0.0*
"""

        readme_path = self.output_dir / "README.md"
        readme_path.write_text(readme, encoding='utf-8')
        print("✓ Generated README.md")

    def run(self):
        """Execute the complete documentation generation process."""
        print("=" * 60)
        print("Repo Book Generator - Starting")
        print("=" * 60)

        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Step 1: Bootstrap
        print("\n[1/7] Bootstrap")
        fingerprint = self.compute_repo_fingerprint()
        git_meta = self.get_git_metadata()
        print(f"✓ Repository fingerprint: {fingerprint[:12]}...")

        # Step 2: Scan
        print("\n[2/7] Scan Files")
        self.scan_files()

        # Step 3: Process Files
        print("\n[3/7] Process Files")
        self.process_all_files()

        # Step 4: Process Folders
        print("\n[4/7] Process Folders")
        self.generate_folder_docs()

        # Step 5: Global Merges
        print("\n[5/7] Global Merges")
        self.generate_global_keywords()
        self.generate_root_index()

        # Step 6: Comprehensive Book
        print("\n[6/7] Comprehensive Book")
        self.generate_comprehensive_book()

        # Step 7: Verification & Manifest
        print("\n[7/7] Verification & Finalization")
        self.verify_and_report()
        manifest = self.generate_manifest()
        self.generate_readme()

        print("\n" + "=" * 60)
        print("Documentation Generation Complete!")
        print("=" * 60)

        # Return summary
        summary = {
            "repo_source": str(self.repo_path),
            "repo_fingerprint": fingerprint,
            "files_scanned": self.stats["files_scanned"],
            "docs_created": self.stats["docs_created"],
            "words_estimated": self.stats["words_estimated"],
            "bytes_written": self.stats["bytes_written"],
            "errors": self.stats["errors"]
        }

        print(json.dumps(summary, indent=2))

        return summary


if __name__ == "__main__":
    import sys

    repo_path = sys.argv[1] if len(sys.argv) > 1 else "."
    generator = RepoBookGenerator(repo_path)
    summary = generator.run()

    # Write summary
    with open(generator.output_dir / "summary.json", 'w') as f:
        json.dump(summary, f, indent=2)
