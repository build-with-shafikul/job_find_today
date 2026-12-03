from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from jobfind.models import JobPost
import re
import asyncio
from playwright.async_api import async_playwright


class Command(BaseCommand):
    help = 'Scrape computer operator jobs from bdjobs.com using browser automation'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=3,
            help='Number of days back to scrape (default: 3)'
        )
        parser.add_argument(
            '--max-pages',
            type=int,
            default=5,
            help='Maximum pages to scrape (default: 5)'
        )
        parser.add_argument(
            '--headless',
            action='store_true',
            default=True,
            help='Run browser in headless mode'
        )

    def handle(self, *args, **options):
        days_back = options['days']
        max_pages = options['max_pages']
        headless = options['headless']
        
        self.stdout.write(f'Scraping computer operator jobs from bdjobs.com (last {days_back} days, max {max_pages} pages)...')
        
        # Run async scraper to get job data
        jobs_data = asyncio.run(self.scrape_bdjobs(max_pages, headless))
        
        # Save to database (sync)
        saved_count = self.save_jobs(jobs_data)
        
        self.stdout.write(
            self.style.SUCCESS(f'Successfully scraped and stored {saved_count} jobs!')
        )

    def save_jobs(self, jobs_data):
        """Save jobs to database (sync)"""
        saved_count = 0
        for job_data in jobs_data:
            job, created = JobPost.objects.get_or_create(
                source_url=job_data['source_url'],
                defaults=job_data
            )
            if created:
                saved_count += 1
                self.stdout.write(f'Created: {job.title} at {job.company}')
            else:
                self.stdout.write(f'Exists: {job.title} at {job.company}')
        return saved_count

    async def scrape_bdjobs(self, max_pages, headless):
        """Scrape bdjobs.com for computer operator jobs"""
        jobs_data = []
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=headless)
            page = await browser.new_page()
            
            for page_num in range(1, max_pages + 1):
                self.stdout.write(f'Scraping page {page_num}...')
                
                url = f'https://bdjobs.com/h/jobs?qOT=&txtsearch=computer%20operator&lang=en&page={page_num}'
                
                try:
                    await page.goto(url, wait_until='networkidle', timeout=30000)
                    await page.wait_for_timeout(2000)
                    
                    # Extract job cards
                    page_jobs = await self.extract_jobs_from_page(page)
                    
                    if not page_jobs:
                        self.stdout.write(f'No jobs found on page {page_num}, stopping.')
                        break
                    
                    jobs_data.extend(page_jobs)
                    self.stdout.write(f'Found {len(page_jobs)} jobs on page {page_num}')
                    
                except Exception as e:
                    self.stdout.write(f'Error on page {page_num}: {e}')
                    continue
            
            await browser.close()
        
        return jobs_data

    async def extract_jobs_from_page(self, page):
        """Extract job data from the current page"""
        jobs = []
        
        # Get all job link elements
        job_links = await page.query_selector_all('main a[href*="/h/details/"]')
        
        for link in job_links:
            try:
                href = await link.get_attribute('href')
                if not href or '/h/details/' not in href:
                    continue
                
                source_url = f'https://bdjobs.com{href}' if href.startswith('/') else href
                
                # Get text content to parse
                text = await link.inner_text()
                
                # Parse job data from the text
                job_data = self.parse_job_text(text, source_url)
                if job_data:
                    jobs.append(job_data)
                    
            except Exception as e:
                self.stdout.write(f'Error extracting job: {e}')
                continue
        
        return jobs

    def parse_job_text(self, text, source_url):
        """Parse job information from the link text"""
        # Text format example:
        # "Computer Operator A and S Media  Dhaka  SSC HSC Diploma in Computer  NA Deadline: 15 Dec 2026"
        
        # Skip non-computer operator jobs
        text_lower = text.lower()
        if not any(keyword in text_lower for keyword in ['computer operator', 'data entry', 'computer data', 'it operator', 'cms operator']):
            return None
        
        # Extract job ID from URL
        job_id_match = re.search(r'/details/(\d+)', source_url)
        job_id = job_id_match.group(1) if job_id_match else 'unknown'
        
        # Parse components
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        full_text = ' '.join(lines)
        
        # Try to extract title, company, location, requirements, experience, deadline
        title = ''
        company = ''
        location = ''
        requirements = ''
        experience = ''
        deadline = ''
        
        # Common patterns
        # Title is usually first part before company
        # Company comes after title
        # Location after company
        # Requirements after location
        # Experience after requirements
        # Deadline at the end
        
        # Split by special markers
        parts = re.split(r'\s*[򪥨]\s*', full_text)
        parts = [p.strip() for p in parts if p.strip()]
        
        if len(parts) >= 1:
            # First part usually has title and company
            first_part = parts[0]
            # Try to separate title and company
            # Title often contains "Computer Operator" or similar
            title_match = re.search(r'(Computer Operator[^A-Z]*|Data Entry[^A-Z]*|IT Operator[^A-Z]*|CMS Operator[^A-Z]*|Receptionist cum Computer[^A-Z]*|Call Center Operator[^A-Z]*|Lab Data Entry[^A-Z]*|Computer Data Entry[^A-Z]*)', first_part)
            if title_match:
                title = title_match.group(1).strip()
                company = first_part.replace(title, '').strip()
            else:
                title = first_part
                company = ''
        
        if len(parts) >= 2:
            location = parts[1]
        
        if len(parts) >= 3:
            requirements = parts[2]
        
        if len(parts) >= 4:
            experience = parts[3]
        
        # Extract deadline
        deadline_match = re.search(r'Deadline:?\s*([^\s]+(?:\s+\d{1,2}\s+\w+\s+\d{4})?)', full_text)
        if deadline_match:
            deadline = deadline_match.group(1).strip()
        
        # Clean up
        title = title.strip() or 'Computer Operator'
        company = company.strip() or 'Unknown Company'
        location = location.strip() or 'Bangladesh'
        requirements = requirements.strip()
        experience = experience.strip()
        
        # Build description
        desc_parts = []
        if requirements:
            desc_parts.append(f'Requirements: {requirements}')
        if experience:
            desc_parts.append(f'Experience: {experience}')
        if deadline:
            desc_parts.append(f'Deadline: {deadline}')
        
        description = ' | '.join(desc_parts) if desc_parts else f'{title} position at {company}.'
        
        # Parse date_posted from deadline or use current date
        date_posted = timezone.now()
        if deadline:
            try:
                # Try to parse deadline date
                from dateutil import parser as date_parser
                parsed_date = date_parser.parse(deadline, fuzzy=True)
                # Assume posted a few days before deadline
                date_posted = parsed_date - timedelta(days=7)
            except:
                pass
        
        return {
            'title': title[:255],
            'company': company[:255],
            'location': location[:255],
            'description': description,
            'date_posted': date_posted,
            'source_url': source_url,
            'source_site': 'bdjobs.com',
            'job_type': 'Full-time',
            'salary': 'Negotiable',
            'requirements': requirements,
        }