"""
jarvis.daymap
=============
DaymapClient: logs into a Daymap school portal via browser automation
(Selenium) using credentials you provide directly in .env, then scrapes
the assessments page for assignment grades.

Uses a persistent Chrome profile (stored under JarvisData\daymap_profile)
so that if your school's Daymap login goes through Google SSO, you only
need to complete that sign-in manually ONCE in the browser window that
pops up -- after that, the saved session is reused automatically,
avoiding repeated automated Google logins (which Google's bot detection
dislikes and may flag/lock).
"""

import os
import re
import time

from .config import get_logger

log = get_logger("daymap")

PROFILE_DIR = os.path.join(os.path.expanduser("~"), "JarvisData", "daymap_profile")

GRADE_PATTERN = re.compile(r"\b([ABCDE][+\-]?)\b")


class DaymapClient:
    def __init__(self, base_url: str, username: str = "", password: str = "",
                 assessments_url: str = "", school_name: str = "",
                 google_email: str = "", chrome_user_data_dir: str = "",
                 chrome_profile_directory: str = "Default"):
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password
        self.assessments_url = assessments_url or self._guess_assessments_url()
        self.school_name = school_name
        self.google_email = google_email
        self.chrome_user_data_dir = chrome_user_data_dir
        self.chrome_profile_directory = chrome_profile_directory
        self.driver = None

    def _guess_assessments_url(self) -> str:
        domain = self.base_url.split("/daymap")[0]
        return f"{domain}/daymap/student/assessments.aspx"

    def _get_driver(self):
        if self.driver:
            return self.driver
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
        except ImportError as e:
            raise ImportError(
                f"Missing dependency for daymap module ({e}). "
                "Run: pip install -r requirements.txt"
            )

        options = Options()
        if self.chrome_user_data_dir:
            options.add_argument(f"--user-data-dir={self.chrome_user_data_dir}")
            options.add_argument(f"--profile-directory={self.chrome_profile_directory}")
        else:
            os.makedirs(PROFILE_DIR, exist_ok=True)
            options.add_argument(f"--user-data-dir={PROFILE_DIR}")
        self.driver = webdriver.Chrome(options=options)
        return self.driver

    def login(self, timeout: int = 25) -> bool:
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC

        driver = self._get_driver()
        driver.get(self.base_url)

        try:
            WebDriverWait(driver, 5).until(
                EC.presence_of_element_located((By.NAME, "username"))
            )
            user_field = driver.find_element(By.NAME, "username")
            pass_field = driver.find_element(By.NAME, "password")
            user_field.clear()
            user_field.send_keys(self.username)
            pass_field.clear()
            pass_field.send_keys(self.password)
            pass_field.submit()
        except Exception:
            log.info("No direct login form found; checking for SSO steps.")

        if self.school_name:
            try:
                from selenium.webdriver.common.keys import Keys

                iframe = WebDriverWait(driver, 8).until(
                    EC.presence_of_element_located((By.TAG_NAME, "iframe"))
                )
                driver.switch_to.frame(iframe)

                search_box = WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.TAG_NAME, "input"))
                )
                search_box.clear()
                search_box.send_keys(self.school_name)
                time.sleep(1.5)

                try:
                    result = WebDriverWait(driver, 4).until(
                        EC.element_to_be_clickable(
                            (By.XPATH, f"//*[contains(text(), '{self.school_name}')]")
                        )
                    )
                    result.click()
                except Exception:
                    search_box.send_keys(Keys.ENTER)
                time.sleep(0.5)

                try:
                    continue_btn = driver.find_element(
                        By.XPATH, "//button[contains(., 'Continue')]"
                    )
                    continue_btn.click()
                except Exception:
                    pass

                driver.switch_to.default_content()
                log.info("Selected school in site picker.")
            except Exception:
                driver.switch_to.default_content()
                log.info("No school site-picker found (or already past it); continuing.")

        if self.google_email:
            try:
                email_field = WebDriverWait(driver, 6).until(
                    EC.presence_of_element_located((By.ID, "identifierId"))
                )
                email_field.clear()
                email_field.send_keys(self.google_email)
                next_btn = driver.find_element(By.ID, "identifierNext")
                next_btn.click()
                log.info("Entered Google account email; complete sign-in manually if prompted.")
                time.sleep(2)
            except Exception:
                log.info("No Google email step found (or already signed in); continuing.")

        try:
            WebDriverWait(driver, timeout).until(
                lambda d: "daymap" in d.current_url.lower()
                and "login" not in d.current_url.lower()
            )
            log.info("Daymap login appears successful.")
            return True
        except Exception:
            log.warning("Could not confirm Daymap login within %ds.", timeout)
            return False

    def get_assignments(self):
        driver = self._get_driver()
        driver.get(self.assessments_url)
        time.sleep(3)

        try:
            from bs4 import BeautifulSoup
        except ImportError as e:
            raise ImportError(
                f"Missing dependency for daymap module ({e}). "
                "Run: pip install -r requirements.txt"
            )

        soup = BeautifulSoup(driver.page_source, "html.parser")
        results = []

        for row in soup.find_all("tr"):
            text = row.get_text(" ", strip=True)
            if not text:
                continue
            match = GRADE_PATTERN.search(text)
            if match:
                grade = match.group(1)
                name = text.replace(grade, "", 1).strip()[:80]
                if name:
                    results.append({"name": name, "grade": grade})

        log.info("Scraped %d assignment/grade entries from Daymap.", len(results))
        return results

    def summarize(self) -> str:
        try:
            if not self.login():
                return "I couldn't log into Daymap this time."
            assignments = self.get_assignments()
        except Exception:
            log.exception("Daymap check failed.")
            return "I ran into a problem checking Daymap."

        if not assignments:
            return "I couldn't find any assignment grades on Daymap."

        a_plus = [a for a in assignments if a["grade"] == "A+"]
        summary = f"You have {len(assignments)} graded assignments on Daymap."
        if a_plus:
            names = ", ".join(a["name"] for a in a_plus[:3])
            summary += f" Congratulations, you got an A plus on {names}!"
        return summary

    def close(self):
        if self.driver:
            try:
                self.driver.quit()
            except Exception:
                pass
