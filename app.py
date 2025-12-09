from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
from flask import Flask, request, jsonify, render_template, Response, stream_with_context
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException, StaleElementReferenceException
from selenium.webdriver.common.action_chains import ActionChains
from fake_useragent import UserAgent
from bs4 import BeautifulSoup, Comment
import re
from urllib.parse import urljoin, urlparse, unquote, quote
import concurrent.futures
import logging
import json
from collections import deque
import time
import queue
import threading
import random
import os
import signal
import psutil
import requests
from datetime import datetime
import csv

app = Flask(__name__)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建一个线程安全的队列来存储进度更新
progress_queue = queue.Queue()

def send_progress_update(domain, status, result=None, pages_scanned=0, stage=None, stage_progress=0, details=None):
    """发送更详细的进度更新到队列"""
    update = {
        'type': 'progress',
        'domain': domain,
        'status': status,
        'result': result if result is not None else {},
        'pagesScanned': pages_scanned,
        'stage': stage,  # 当前阶段：'checking_common', 'hunter_io', 'snov_io', 'google_dork', 'website_scan'
        'stageProgress': stage_progress,  # 当前阶段的进度（0-100）
        'details': details or {},  # 额外的详细信息
        'timestamp': time.strftime('%H:%M:%S')
    }
    try:
        progress_queue.put(json.dumps(update) + '\n')
        logger.debug(f"Sent progress update: {update}")
    except Exception as e:
        logger.error(f"Error sending progress update: {str(e)}")

def setup_undetected_driver():
    """配置并初始化 undetected-chromedriver - 最终优化版本"""
    try:
        options = uc.ChromeOptions()
        
        # 基本设置
        options.add_argument('--no-sandbox')
        options.add_argument('--start-maximized')  # 最大化窗口
        options.add_argument('--disable-popup-blocking')  # 禁用弹窗拦截
        options.add_argument('--disable-notifications')  # 禁用通知
        options.add_argument('--disable-dev-shm-usage')
        
        # 高级反检测设置
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_argument('--disable-automation')
        options.add_argument('--disable-infobars')
        
        # 性能优化
        options.add_argument('--ignore-certificate-errors')
        options.add_argument('--disable-gpu')
        options.add_argument('--no-first-run')
        options.add_argument('--no-service-autorun')
        options.add_argument('--password-store=basic')
        options.add_argument('--no-default-browser-check')
        
        # 使用随机生成的 User-Agent
        ua = UserAgent()
        options.add_argument(f'--user-agent={ua.random}')
        
        # 添加随机指纹信息
        options.add_argument(f'--window-size={random.randint(1050, 1920)},{random.randint(800, 1080)}')
        
        # 智能ChromeDriver版本管理
        driver = None
        error_messages = []
        
        # 方法1: 尝试使用webdriver-manager自动管理版本
        try:
            logger.info("尝试使用webdriver-manager自动管理ChromeDriver版本...")
            service = Service(ChromeDriverManager().install())
            driver = uc.Chrome(service=service, options=options)
            logger.info("✅ webdriver-manager成功启动Chrome")
        except Exception as e1:
            error_messages.append(f"webdriver-manager失败: {str(e1)}")
            logger.warning(f"webdriver-manager失败，尝试其他方法: {str(e1)}")
            
            # 方法2: 尝试直接使用Chrome（undetected-chromedriver的自动管理）
            try:
                logger.info("尝试使用undetected-chromedriver自动管理...")
                driver = uc.Chrome(options=options, version_main=None)
                logger.info("✅ undetected-chromedriver成功启动Chrome")
            except Exception as e2:
                error_messages.append(f"undetected-chromedriver失败: {str(e2)}")
                logger.warning(f"undetected-chromedriver失败: {str(e2)}")
                
                # 方法3: 尝试使用headless模式
                try:
                    logger.info("尝试使用headless模式...")
                    options.add_argument('--headless')
                    driver = uc.Chrome(options=options, version_main=None)
                    logger.info("✅ headless模式成功启动Chrome")
                except Exception as e3:
                    error_messages.append(f"headless模式失败: {str(e3)}")
                    logger.warning(f"headless模式失败: {str(e3)}")
        
        if driver is None:
            # 如果所有方法都失败，抛出详细错误信息
            error_msg = "所有ChromeDriver启动方法都失败了:\n" + "\n".join(error_messages)
            logger.error(error_msg)
            raise Exception(error_msg)
        
        # 设置页面加载超时
        driver.set_page_load_timeout(30)
        driver.set_script_timeout(30)
        
        # 随机设置窗口位置
        driver.set_window_position(random.randint(0, 100), random.randint(0, 100))
        
        return driver
    except Exception as e:
        logger.error(f"Error setting up undetected-chromedriver: {str(e)}")
        raise

def natural_scroll(driver):
    """模拟更自然的人工滚动行为"""
    try:
        # 获取页面高度
        last_height = driver.execute_script("return document.body.scrollHeight")
        viewport_height = driver.execute_script("return window.innerHeight")
        
        # 随机决定滚动次数 (3-7次)
        scroll_attempts = random.randint(3, 7)
        
        for i in range(scroll_attempts):
            # 随机决定滚动行为
            scroll_type = random.choice(['smooth', 'chunk', 'jump'])
            
            if scroll_type == 'smooth':
                # 平滑滚动：每次滚动一小段，模拟人类缓慢滚动
                current_position = driver.execute_script("return window.pageYOffset")
                target_position = min(current_position + viewport_height * random.uniform(0.5, 0.8),
                                   last_height)
                
                # 分成多个小步骤平滑滚动
                steps = random.randint(5, 10)
                for step in range(steps):
                    next_position = current_position + (target_position - current_position) * (step + 1) / steps
                    driver.execute_script(f"window.scrollTo(0, {next_position})")
                    time.sleep(random.uniform(0.1, 0.3))
                
            elif scroll_type == 'chunk':
                # 分块滚动：一次滚动一大块，但不是整页
                scroll_amount = random.uniform(0.6, 0.9)
                driver.execute_script(f"window.scrollTo(0, document.body.scrollHeight * {scroll_amount});")
                
            else:  # jump
                # 跳跃滚动：直接跳到某个位置
                jump_position = random.uniform(0.3, 0.8) * last_height
                driver.execute_script(f"window.scrollTo(0, {jump_position});")
            
            # 随机等待时间
            time.sleep(random.uniform(0.5, 2.0))
            
            # 有时候会稍微向上滚动一点
            if random.random() < 0.3:
                current_position = driver.execute_script("return window.pageYOffset")
                upward_scroll = current_position - random.uniform(100, 300)
                if upward_scroll > 0:
                    driver.execute_script(f"window.scrollTo(0, {upward_scroll});")
                    time.sleep(random.uniform(0.3, 0.7))
            
            # 检查是否有新内容加载
            new_height = driver.execute_script("return document.body.scrollHeight")
            if new_height != last_height:
                last_height = new_height
                # 如果页面变长了，可能需要多滚动几次
                if random.random() < 0.5:
                    scroll_attempts += 1
        
        # 随机决定是否返回顶部
        if random.random() < 0.2:
            # 平滑返回顶部
            current_position = driver.execute_script("return window.pageYOffset")
            steps = random.randint(5, 10)
            for step in range(steps):
                next_position = current_position * (steps - step - 1) / steps
                driver.execute_script(f"window.scrollTo(0, {next_position})")
                time.sleep(random.uniform(0.1, 0.2))
            
            time.sleep(random.uniform(0.5, 1.0))
            
    except Exception as e:
        logger.error(f"Error during natural scroll: {str(e)}")

def simulate_human_interaction(driver):
    """模拟人类的鼠标移动和交互行为"""
    try:
        # 创建 ActionChains 实例
        actions = ActionChains(driver)
        
        # 获取视窗大小
        viewport_width = driver.execute_script("return window.innerWidth")
        viewport_height = driver.execute_script("return window.innerHeight")
        
        # 执行2-4次随机鼠标移动
        for _ in range(random.randint(2, 4)):
            # 随机目标位置
            x = random.randint(0, viewport_width)
            y = random.randint(0, viewport_height)
            
            # 使用三次贝塞尔曲线模拟自然的鼠标移动路径
            control_points = [
                (x, y),  # 起点
                (random.randint(0, viewport_width), random.randint(0, viewport_height)),  # 控制点1
                (random.randint(0, viewport_width), random.randint(0, viewport_height)),  # 控制点2
                (random.randint(0, viewport_width), random.randint(0, viewport_height))   # 终点
            ]
            
            # 分步移动鼠标
            steps = 10
            for i in range(steps):
                t = i / steps
                # 三次贝塞尔曲线计算
                x = int((1-t)**3 * control_points[0][0] + 
                       3*(1-t)**2 * t * control_points[1][0] + 
                       3*(1-t) * t**2 * control_points[2][0] + 
                       t**3 * control_points[3][0])
                
                y = int((1-t)**3 * control_points[0][1] + 
                       3*(1-t)**2 * t * control_points[1][1] + 
                       3*(1-t) * t**2 * control_points[2][1] + 
                       t**3 * control_points[3][1])
                
                actions.move_by_offset(x, y)
                actions.pause(random.uniform(0.1, 0.3))
            
            # 执行移动
            actions.perform()
            
            # 随机暂停
            time.sleep(random.uniform(0.5, 1.5))
            
            # 有时随机点击（避开链接和按钮）
            if random.random() < 0.3:
                try:
                    # 找到一个安全的可点击区域（例如空白处）
                    elements = driver.find_elements(By.TAG_NAME, "body")
                    if elements:
                        element = elements[0]
                        # 获取元素位置和大小
                        location = element.location
                        size = element.size
                        # 在元素内随机位置点击
                        click_x = location['x'] + random.randint(0, size['width'])
                        click_y = location['y'] + random.randint(0, size['height'])
                        actions.move_to_element_with_offset(element, click_x, click_y)
                        actions.click()
                        actions.perform()
                        time.sleep(random.uniform(0.3, 0.7))
                except Exception as e:
                    logger.debug(f"Skip clicking due to: {str(e)}")
                    
    except Exception as e:
        logger.error(f"Error during human interaction simulation: {str(e)}")

def random_sleep():
    """随机等待时间，模拟人类行为"""
    # 生成一个偏向较短等待时间的随机值
    wait_time = random.gammavariate(alpha=2, beta=1)
    # 限制等待时间在合理范围内
    wait_time = min(max(wait_time, 0.5), 3.0)
    time.sleep(wait_time)

def extract_emails_from_text(text, domain):
    """使用增强的模式提取邮箱地址"""
    try:
        emails = set()
        
        # 1. 标准邮箱模式
        standard_pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
        emails.update(re.findall(standard_pattern, text))
        
        # 2. 处理HTML编码的邮箱
        decoded_text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&#64;', '@')
        decoded_text = decoded_text.replace('[at]', '@').replace('(at)', '@').replace(' at ', '@')
        decoded_text = decoded_text.replace('[dot]', '.').replace('(dot)', '.').replace(' dot ', '.')
        emails.update(re.findall(standard_pattern, decoded_text))
        
        # 3. 查找混淆的邮箱格式
        obfuscated_patterns = [
            # 带括号的格式：name(at)domain(dot)com
            r'([a-zA-Z0-9._%+-]+)\s*[\[\(\{](?:at|@)[\]\)\}]\s*([a-zA-Z0-9.-]+)\s*[\[\(\{](?:dot|\.)\s*[\]\)\}]\s*([a-zA-Z]{2,})',
            # 空格分隔的格式：name at domain dot com
            r'([a-zA-Z0-9._%+-]+)\s+(?:at|@)\s+([a-zA-Z0-9.-]+)\s+(?:dot|\.)\s+([a-zA-Z]{2,})',
            # JavaScript混淆格式：'name' + '@' + 'domain.com'
            r"'([a-zA-Z0-9._%+-]+)'\s*\+\s*'@'\s*\+\s*'([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})'",
            # Unicode编码格式
            r'([a-zA-Z0-9._%+-]+)&#64;([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',
            # 带说明的格式：email: name at domain.com
            r'(?:email|mail|contact|e-mail):\s*([a-zA-Z0-9._%+-]+)\s*(?:@|at|\[at\]|\(at\))\s*([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',
        ]
        
        for pattern in obfuscated_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                if len(match.groups()) == 2:
                    email = f"{match.group(1)}@{match.group(2)}"
                elif len(match.groups()) == 3:
                    email = f"{match.group(1)}@{match.group(2)}.{match.group(3)}"
                emails.add(email)
        
        # 4. 处理可能的URL编码
        url_encoded_text = unquote(text)
        if url_encoded_text != text:
            emails.update(re.findall(standard_pattern, url_encoded_text))
        
        # 过滤并验证邮箱
        valid_emails = set()
        for email in emails:
            email = email.strip().lower()
            if is_valid_email(email, domain):
                valid_emails.add(email)
        
        return valid_emails
    except Exception as e:
        logger.error(f"Error extracting emails: {str(e)}")
        return set()

def extract_emails_from_javascript(driver, domain):
    """从JavaScript代码中提取邮箱"""
    try:
        # 获取所有script标签内容
        scripts = driver.execute_script("""
            var scripts = document.getElementsByTagName('script');
            var contents = [];
            for(var i = 0; i < scripts.length; i++) {
                contents.push(scripts[i].textContent);
            }
            return contents;
        """)
        
        emails = set()
        for script in scripts:
            # 查找可能包含邮箱的变量赋值
            email_vars = re.finditer(r'(?:var|let|const)\s+\w+\s*=\s*[\'"]([^\'"]*)[\'"]\s*\+?\s*[\'"]?@[\'"]?\s*\+?\s*[\'"]([^\'"]*)[\'"]', script)
            for match in email_vars:
                email = f"{match.group(1)}@{match.group(2)}"
                if is_valid_email(email, domain):
                    emails.add(email)
        
        return emails
    except Exception as e:
        logger.error(f"Error extracting emails from JavaScript: {str(e)}")
        return set()

def extract_emails_from_comments(soup, domain):
    """从HTML注释中提取邮箱"""
    try:
        emails = set()
        comments = soup.find_all(string=lambda text: isinstance(text, Comment))
        
        for comment in comments:
            comment_emails = extract_emails_from_text(comment, domain)
            emails.update(comment_emails)
        
        return emails
    except Exception as e:
        logger.error(f"Error extracting emails from comments: {str(e)}")
        return set()

def extract_emails_from_meta(soup, domain):
    """从meta标签中提取邮箱"""
    try:
        emails = set()
        meta_tags = soup.find_all('meta')
        
        for meta in meta_tags:
            # 检查所有meta标签的属性
            for attr in meta.attrs.values():
                if isinstance(attr, str):
                    meta_emails = extract_emails_from_text(attr, domain)
                    emails.update(meta_emails)
        
        return emails
    except Exception as e:
        logger.error(f"Error extracting emails from meta tags: {str(e)}")
        return set()

def check_common_email_patterns(domain):
    """检查常见的邮箱模式"""
    common_patterns = [
        f"info@{domain}",
        f"contact@{domain}",
        f"support@{domain}",
        f"press@{domain}",
        f"media@{domain}",
        f"help@{domain}",
        f"sales@{domain}",
        f"marketing@{domain}",
        f"pr@{domain}",
        f"webmaster@{domain}",
        f"admin@{domain}",
        f"hello@{domain}",
        f"inquiries@{domain}",
        f"feedback@{domain}",
        f"office@{domain}"
    ]
    
    valid_emails = set()
    for email in common_patterns:
        try:
            # 这里可以添加邮箱验证逻辑
            # 例如使用DNS查询或其他方法验证邮箱是否存在
            if is_valid_email(email, domain):
                valid_emails.add(email)
        except Exception:
            continue
    
    return valid_emails

def is_valid_email(email, domain):
    """验证邮箱地址的有效性"""
    try:
        email = email.lower()
        domain = domain.lower()
        
        # 排除明显的无效邮箱
        invalid_patterns = [
            'example', 'test@', '@test', 'sample', 'demo', 'temp@',
            'noreply', 'no-reply', 'donotreply', 'do-not-reply',
            'anonymous', 'username', 'user.name', 'email@'
        ]
        
        if any(pattern in email for pattern in invalid_patterns):
            return False
            
        # 检查基本格式
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            return False
            
        # 检查域名匹配
        return (email.endswith('@' + domain) or 
                any(email.endswith('@' + subdomain) 
                    for subdomain in [
                        f'mail.{domain}', f'email.{domain}', 
                        f'contact.{domain}', f'info.{domain}',
                        f'press.{domain}', f'media.{domain}',
                        f'support.{domain}', f'news.{domain}'
                    ]))
    except:
        return False

def kill_process_tree(pid):
    """终止进程及其子进程"""
    try:
        parent = psutil.Process(pid)
        children = parent.children(recursive=True)
        for child in children:
            child.kill()
        parent.kill()
    except:
        pass

def extract_contact_info(soup, domain):
    """提取更多类型的联系信息"""
    contact_info = set()
    
    # 查找所有可能包含联系信息的元素
    contact_elements = soup.find_all(
        lambda tag: any(keyword in str(tag).lower() 
                       for keyword in ['contact', 'email', 'mail', 'phone', 
                                     'tel', 'fax', 'address', 'support'])
    )
    
    for element in contact_elements:
        # 提取文本内容
        text = element.get_text()
        # 查找邮箱
        emails = extract_emails_from_text(text, domain)
        contact_info.update(emails)
        
        # 查找数据属性中的信息
        for attr in element.attrs:
            if isinstance(element.attrs[attr], str):
                attr_emails = extract_emails_from_text(element.attrs[attr], domain)
                contact_info.update(attr_emails)
    
    return contact_info

def google_dork_search(domain):
    """使用 Google Dorking 技术搜索邮箱"""
    found_emails = set()
    
    # 构建搜索查询
    dork_queries = [
        f'site:{domain} intext:"@{domain}"',  # 基本邮箱搜索
        f'site:{domain} "contact us" | "media kit" | "press contact" | "contact press"',  # 联系页面
        f'site:{domain} filetype:pdf intext:"@{domain}"',  # PDF文件中的邮箱
        f'site:{domain} "email" | "contact" | "staff" | "team" | "about us"',  # 其他可能包含邮箱的页面
        f'site:{domain} "mailto:" | "email us" | "write to"',  # 邮件链接
        f'site:{domain} inurl:contact | inurl:about | inurl:staff | inurl:team',  # URL中包含关键词
        f'site:{domain} "get in touch" | "reach out" | "drop us a line"',  # 联系相关短语
    ]
    
    ua = UserAgent()
    
    for query in dork_queries:
        try:
            # 对查询进行编码
            encoded_query = quote(query)
            url = f"https://www.google.com/search?q={encoded_query}&num=100"
            
            # 设置请求头
            headers = {
                'User-Agent': ua.random,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'TE': 'Trailers'
            }
            
            # 发送请求
            response = requests.get(url, headers=headers, timeout=15)
            
            if response.status_code == 200:
                # 解析搜索结果
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 提取搜索结果链接
                search_results = soup.find_all('div', class_='g')
                
                for result in search_results:
                    try:
                        # 获取结果文本
                        result_text = result.get_text()
                        
                        # 提取邮箱
                        emails = extract_emails_from_text(result_text, domain)
                        found_emails.update(emails)
                        
                        # 获取结果URL
                        link_element = result.find('a')
                        if link_element and 'href' in link_element.attrs:
                            result_url = link_element['href']
                            if result_url.startswith('/url?q='):
                                result_url = result_url.split('/url?q=')[1].split('&')[0]
                            
                            # 如果是PDF文件，尝试直接下载并提取
                            if result_url.lower().endswith('.pdf'):
                                try:
                                    pdf_response = requests.get(result_url, headers=headers, timeout=10)
                                    if pdf_response.status_code == 200:
                                        pdf_text = pdf_response.text
                                        pdf_emails = extract_emails_from_text(pdf_text, domain)
                                        found_emails.update(pdf_emails)
                                except Exception as e:
                                    logger.debug(f"Error processing PDF {result_url}: {str(e)}")
                            
                    except Exception as e:
                        logger.debug(f"Error processing search result: {str(e)}")
                        continue
            
            # 随机延时，避免被封
            time.sleep(random.uniform(2, 5))
            
        except Exception as e:
            logger.error(f"Error during Google search for query '{query}': {str(e)}")
            continue
    
    return found_emails

def search_with_hunter_io(domain, api_key=None):
    """使用 Hunter.io API 搜索邮箱"""
    if not api_key:
        return set()
        
    found_emails = set()
    try:
        # Hunter.io API endpoint
        url = f"https://api.hunter.io/v2/domain-search"
        
        params = {
            'domain': domain,
            'api_key': api_key,
            'limit': 100
        }
        
        response = requests.get(url, params=params, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            if 'data' in data and 'emails' in data['data']:
                for email_data in data['data']['emails']:
                    email = email_data.get('value', '')
                    if email and is_valid_email(email, domain):
                        found_emails.add(email)
                        
                # 获取邮箱模式
                if 'pattern' in data['data']:
                    pattern = data['data']['pattern']
                    logger.info(f"Found email pattern for {domain}: {pattern}")
                    
        elif response.status_code == 429:  # Rate limit
            logger.warning("Hunter.io rate limit reached")
        else:
            logger.error(f"Hunter.io API error: {response.status_code}")
            
    except Exception as e:
        logger.error(f"Error using Hunter.io API: {str(e)}")
        
    return found_emails

def search_with_snov_io(domain, client_id=None, client_secret=None):
    """使用 Snov.io API 搜索邮箱"""
    if not client_id or not client_secret:
        return set()
        
    found_emails = set()
    try:
        # 首先获取访问令牌
        auth_url = "https://api.snov.io/v1/oauth/access_token"
        auth_data = {
            'grant_type': 'client_credentials',
            'client_id': client_id,
            'client_secret': client_secret
        }
        
        auth_response = requests.post(auth_url, json=auth_data, timeout=30)
        
        if auth_response.status_code == 200:
            access_token = auth_response.json().get('access_token')
            
            # 使用令牌查找域名邮箱
            search_url = "https://api.snov.io/v1/get-domain-emails-count"
            headers = {'Authorization': f'Bearer {access_token}'}
            
            search_data = {'domain': domain}
            search_response = requests.post(search_url, json=search_data, headers=headers, timeout=30)
            
            if search_response.status_code == 200:
                result = search_response.json()
                if result.get('success') and result.get('result', {}).get('emails_count', 0) > 0:
                    # 获取详细邮箱列表
                    emails_url = "https://api.snov.io/v1/get-domain-emails-with-info"
                    emails_data = {
                        'domain': domain,
                        'type': 'all',
                        'limit': 100,
                        'lastId': 0
                    }
                    
                    emails_response = requests.post(emails_url, json=emails_data, headers=headers, timeout=30)
                    
                    if emails_response.status_code == 200:
                        emails_result = emails_response.json()
                        if emails_result.get('success'):
                            for email_data in emails_result.get('emails', []):
                                email = email_data.get('email', '')
                                if email and is_valid_email(email, domain):
                                    found_emails.add(email)
                                    
    except Exception as e:
        logger.error(f"Error using Snov.io API: {str(e)}")
        
    return found_emails

def get_api_keys():
    """从环境变量或配置文件获取API密钥"""
    try:
        # 首先尝试从环境变量获取
        hunter_api_key = os.getenv('HUNTER_API_KEY')
        snov_client_id = os.getenv('SNOV_CLIENT_ID')
        snov_client_secret = os.getenv('SNOV_CLIENT_SECRET')
        
        # 如果环境变量中没有，尝试从配置文件读取
        if not all([hunter_api_key, snov_client_id, snov_client_secret]):
            config_file = 'config.json'
            if os.path.exists(config_file):
                with open(config_file, 'r') as f:
                    config = json.load(f)
                    hunter_api_key = config.get('hunter_api_key', hunter_api_key)
                    snov_client_id = config.get('snov_client_id', snov_client_id)
                    snov_client_secret = config.get('snov_client_secret', snov_client_secret)
                    
        return hunter_api_key, snov_client_id, snov_client_secret
        
    except Exception as e:
        logger.error(f"Error loading API keys: {str(e)}")
        return None, None, None

def analyze_website_structure(domain, driver):
    """分析网站结构，寻找重要页面"""
    important_pages = {
        'press': {
            'keywords': ['press', 'media', 'news', 'newsroom', 'press-releases', 'media-kit', 'press-kit'],
            'found_urls': [],
            'importance': 'high',
            'description': '媒体/新闻资料页面，通常包含公关和媒体联系邮箱'
        },
        'about': {
            'keywords': ['about', 'about-us', 'team', 'management', 'leadership', 'executives', 'founders'],
            'found_urls': [],
            'importance': 'high',
            'description': '团队介绍页面，可能包含高管或创始人邮箱'
        },
        'legal': {
            'keywords': ['legal', 'privacy', 'privacy-policy', 'terms', 'compliance', 'gdpr'],
            'found_urls': [],
            'importance': 'medium',
            'description': '法律/隐私政策页面，通常包含法务部门邮箱'
        },
        'investor': {
            'keywords': ['investor', 'investors', 'ir', 'investor-relations', 'shareholders'],
            'found_urls': [],
            'importance': 'high',
            'description': '投资者关系页面，上市公司必备联系方式'
        },
        'contact': {
            'keywords': ['contact', 'contact-us', 'support', 'help', 'reach-us', 'get-in-touch'],
            'found_urls': [],
            'importance': 'high',
            'description': '联系页面，直接的联系方式'
        }
    }
    
    analysis_report = {
        'domain': domain,
        'important_pages': important_pages,
        'manual_check_needed': False,
        'suggestions': [],
        'potential_pages': []
    }
    
    try:
        # 访问主页
        base_url = f"https://{domain}" if not domain.startswith(('http://', 'https://')) else domain
        driver.get(base_url)
        
        # 等待页面加载
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # 获取所有链接
        links = driver.find_elements(By.TAG_NAME, "a")
        
        # 分析每个链接
        for link in links:
            try:
                href = link.get_attribute('href')
                if not href:
                    continue
                    
                href_lower = href.lower()
                link_text = link.text.lower()
                
                # 检查每个重要页面类型
                for page_type, info in important_pages.items():
                    if any(keyword in href_lower or keyword in link_text 
                          for keyword in info['keywords']):
                        info['found_urls'].append({
                            'url': href,
                            'text': link.text,
                            'checked': False
                        })
                        
            except Exception as e:
                continue
                
        # 生成分析报告
        total_important_urls = sum(len(info['found_urls']) 
                                 for info in important_pages.values())
        
        if total_important_urls == 0:
            analysis_report['manual_check_needed'] = True
            analysis_report['suggestions'].append(
                "未找到任何重要页面的链接，建议手动检查网站导航和页脚区域。"
            )
        
        # 为每种页面类型生成建议
        for page_type, info in important_pages.items():
            if not info['found_urls']:
                analysis_report['suggestions'].append(
                    f"未找到{info['description']}，建议手动搜索关键词: {', '.join(info['keywords'])}"
                )
            else:
                analysis_report['potential_pages'].extend(info['found_urls'])
                
        # 添加其他建议
        if 'investor' in important_pages and important_pages['investor']['found_urls']:
            analysis_report['suggestions'].append(
                "发现投资者关系页面，该公司可能是上市公司，建议查找年报(10-K)和季报(10-Q)中的联系方式。"
            )
            
        if 'press' in important_pages and important_pages['press']['found_urls']:
            analysis_report['suggestions'].append(
                "发现媒体相关页面，建议查找新闻稿和媒体联系人信息。"
            )
            
    except Exception as e:
        logger.error(f"Error analyzing website structure: {str(e)}")
        analysis_report['manual_check_needed'] = True
        analysis_report['suggestions'].append(
            f"网站分析过程中出错: {str(e)}，建议手动检查。"
        )
        
    return analysis_report

def generate_manual_check_guide(domain, found_emails, analysis_report):
    """生成人工检查指南"""
    guide = {
        'domain': domain,
        'found_emails': list(found_emails),
        'analysis': analysis_report,
        'manual_steps': [],
        'google_dork_queries': []
    }
    
    # 如果没有找到邮箱，添加更多建议
    if not found_emails:
        guide['manual_steps'].extend([
            "1. 检查网站页脚区域的联系信息",
            "2. 查看 'Contact Us' 页面的源代码中是否有隐藏的邮箱地址",
            "3. 检查JavaScript文件中的联系信息",
            "4. 查看公司的社交媒体账号简介"
        ])
        
        # 添加高级Google搜索查询
        guide['google_dork_queries'].extend([
            f'site:{domain} "email" OR "contact" OR "contact us" filetype:pdf',
            f'site:{domain} "mailto:" OR "email us" OR "contact us"',
            f'site:{domain} "press" OR "media" OR "contact" ext:pdf',
            f'site:{domain} "@{domain}" OR "email" OR "contact" inurl:about',
            f'site:{domain} "investor relations" OR "IR contact" OR "press contact"'
        ])
    
    # 根据分析报告添加具体建议
    if analysis_report['potential_pages']:
        guide['manual_steps'].append("\n重点检查以下页面:")
        for page in analysis_report['potential_pages']:
            guide['manual_steps'].append(
                f"- {page['url']} ({page['text']})"
            )
    
    # 添加分析报告中的建议
    if analysis_report['suggestions']:
        guide['manual_steps'].append("\n其他建议:")
        guide['manual_steps'].extend(analysis_report['suggestions'])
    
    return guide

def wait_for_dynamic_content(driver, timeout=10):
    """等待动态内容加载完成"""
    try:
        # 等待jQuery加载完成（如果使用）
        try:
            driver.execute_script("""
                if (typeof jQuery !== 'undefined') {
                    return jQuery.active === 0;
                }
                return true;
            """)
        except:
            pass
        
        # 等待所有AJAX请求完成
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        
        # 等待一小段时间让动态内容渲染
        time.sleep(random.uniform(0.5, 1.5))
        
        # 检查是否有懒加载内容
        try:
            driver.execute_script("""
                // 触发滚动事件，触发懒加载
                window.scrollTo(0, document.body.scrollHeight);
                setTimeout(function() {
                    window.scrollTo(0, 0);
                }, 500);
            """)
            time.sleep(random.uniform(0.5, 1.0))
        except:
            pass
        
    except Exception as e:
        logger.debug(f"Error waiting for dynamic content: {str(e)}")

def interact_with_contact_forms(driver):
    """尝试与联系表单交互以触发邮箱显示"""
    try:
        # 查找联系表单
        contact_forms = driver.find_elements(By.CSS_SELECTOR, 
            'form[action*="contact"], form[id*="contact"], form[class*="contact"], '
            'form[action*="mail"], form[id*="mail"], form[class*="mail"]')
        
        for form in contact_forms[:2]:  # 限制数量
            try:
                # 尝试填写表单字段（不提交）
                inputs = form.find_elements(By.TAG_NAME, 'input')
                for inp in inputs[:3]:  # 只填写前3个字段
                    try:
                        input_type = inp.get_attribute('type')
                        if input_type in ['text', 'email', 'textarea']:
                            inp.send_keys('test')
                            time.sleep(0.2)
                    except:
                        continue
                
                # 触发change事件，可能显示隐藏的邮箱
                driver.execute_script("""
                    var event = new Event('change', { bubbles: true });
                    arguments[0].dispatchEvent(event);
                """, form)
                time.sleep(0.5)
            except:
                continue
    except Exception as e:
        logger.debug(f"Error interacting with contact forms: {str(e)}")

def extract_emails_from_iframes(driver, domain):
    """从iframe中提取邮箱"""
    emails = set()
    try:
        iframes = driver.find_elements(By.TAG_NAME, "iframe")
        for iframe in iframes[:5]:  # 限制iframe数量，避免过多
            try:
                driver.switch_to.frame(iframe)
                iframe_source = driver.page_source
                iframe_soup = BeautifulSoup(iframe_source, 'html.parser')
                iframe_emails = extract_emails_from_text(iframe_soup.get_text(), domain)
                emails.update(iframe_emails)
                # 也检查iframe中的JavaScript
                iframe_js_emails = extract_emails_from_javascript(driver, domain)
                emails.update(iframe_js_emails)
                driver.switch_to.default_content()
            except:
                try:
                    driver.switch_to.default_content()
                except:
                    pass
                continue
    except Exception as e:
        logger.debug(f"Error extracting emails from iframes: {str(e)}")
    return emails

def extract_emails_from_css(soup, domain):
    """从CSS样式中提取邮箱"""
    emails = set()
    try:
        # 检查style标签
        style_elements = soup.find_all('style')
        for style in style_elements:
            if style.string:
                style_emails = extract_emails_from_text(style.string, domain)
                emails.update(style_emails)
        
        # 检查内联样式
        for element in soup.find_all(attrs={"style": True}):
            style_attr = element.get('style', '')
            style_emails = extract_emails_from_text(style_attr, domain)
            emails.update(style_emails)
    except Exception as e:
        logger.debug(f"Error extracting emails from CSS: {str(e)}")
    return emails

def extract_emails_from_hidden_elements(driver, domain):
    """从隐藏元素中提取邮箱（某些网站使用CSS隐藏邮箱）"""
    emails = set()
    try:
        # 获取所有元素，包括隐藏的
        hidden_elements = driver.execute_script("""
            var elements = document.querySelectorAll('*');
            var hidden = [];
            for(var i = 0; i < elements.length; i++) {
                var style = window.getComputedStyle(elements[i]);
                if(style.display === 'none' || style.visibility === 'hidden' || 
                   style.opacity === '0' || elements[i].offsetParent === null) {
                    hidden.push(elements[i].textContent || elements[i].innerText || '');
                }
            }
            return hidden.join(' ');
        """)
        if hidden_elements:
            hidden_emails = extract_emails_from_text(hidden_elements, domain)
            emails.update(hidden_emails)
    except Exception as e:
        logger.debug(f"Error extracting emails from hidden elements: {str(e)}")
    return emails

def scrape_with_selenium(driver, url, domain):
    """使用Selenium抓取单个页面 - 全面增强版，确保抓取所有邮箱"""
    try:
        driver.get(url)
        
        # 等待页面加载
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        
        # 等待动态内容加载
        wait_for_dynamic_content(driver)
        
        # 随机等待一小段时间
        time.sleep(random.uniform(1.5, 3.0))
        
        # 模拟自然滚动
        natural_scroll(driver)
        
        # 尝试与联系表单交互
        interact_with_contact_forms(driver)
        
        # 再次滚动，确保所有内容加载
        try:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(random.uniform(1.0, 2.0))
            driver.execute_script("window.scrollTo(0, 0);")
            time.sleep(random.uniform(0.5, 1.0))
        except:
            pass
        
        # 获取页面源码
        page_source = driver.page_source
        soup = BeautifulSoup(page_source, 'html.parser')
        
        # 收集邮箱
        emails = set()
        
        # 1. 从页面文本中提取
        text_emails = extract_emails_from_text(soup.get_text(), domain)
        emails.update(text_emails)
        
        # 2. 从JavaScript中提取
        js_emails = extract_emails_from_javascript(driver, domain)
        emails.update(js_emails)
        
        # 3. 从HTML注释中提取
        comment_emails = extract_emails_from_comments(soup, domain)
        emails.update(comment_emails)
        
        # 4. 从meta标签中提取
        meta_emails = extract_emails_from_meta(soup, domain)
        emails.update(meta_emails)
        
        # 5. 检查数据属性（扩展更多属性）
        for element in soup.find_all(['a', 'div', 'span', 'input', 'meta', 'button', 'form', 'p', 'li', 'td', 'th']):
            for attr in ['href', 'data-email', 'value', 'content', 'data-contact', 
                        'data-mail', 'data-address', 'data-info', 'aria-label', 
                        'title', 'placeholder', 'data-href', 'data-url', 'data-value']:
                value = element.get(attr, '')
                if not value:
                    continue
                    
                # 处理mailto链接
                if 'mailto:' in value.lower():
                    try:
                        email = value.split('mailto:')[1].split('?')[0].strip()
                        if is_valid_email(email, domain):
                            emails.add(email)
                    except:
                        pass
                
                # 从属性值中提取邮箱
                attr_emails = extract_emails_from_text(value, domain)
                emails.update(attr_emails)
        
        # 6. 检查onclick属性中的邮箱
        elements_with_onclick = soup.find_all(attrs={"onclick": re.compile(r'mail|email|contact', re.I)})
        for element in elements_with_onclick:
            onclick = element.get('onclick', '')
            onclick_emails = extract_emails_from_text(onclick, domain)
            emails.update(onclick_emails)
        
        # 7. 检查所有data属性中的邮箱（更全面的搜索）
        for element in soup.find_all(attrs=lambda x: x and any(k.startswith('data-') for k in x.keys())):
            for attr_name, attr_value in element.attrs.items():
                if isinstance(attr_value, str) and ('@' in attr_value or 'mail' in attr_name.lower()):
                    attr_emails = extract_emails_from_text(attr_value, domain)
                    emails.update(attr_emails)
        
        # 8. 从CSS样式中提取
        css_emails = extract_emails_from_css(soup, domain)
        emails.update(css_emails)
        
        # 9. 从iframe中提取
        iframe_emails = extract_emails_from_iframes(driver, domain)
        emails.update(iframe_emails)
        
        # 10. 从隐藏元素中提取
        hidden_emails = extract_emails_from_hidden_elements(driver, domain)
        emails.update(hidden_emails)
        
        # 11. 检查SVG元素中的邮箱
        svg_elements = soup.find_all('svg')
        for svg in svg_elements:
            svg_text = svg.get_text()
            svg_emails = extract_emails_from_text(svg_text, domain)
            emails.update(svg_emails)
            # 检查SVG属性
            for attr_name, attr_value in svg.attrs.items():
                if isinstance(attr_value, str):
                    svg_attr_emails = extract_emails_from_text(attr_value, domain)
                    emails.update(svg_attr_emails)
        
        # 12. 检查所有链接的href属性（包括相对路径）
        for link in soup.find_all('a', href=True):
            href = link.get('href', '')
            if href:
                link_emails = extract_emails_from_text(href, domain)
                emails.update(link_emails)
        
        # 13. 检查表单的action属性
        for form in soup.find_all('form', action=True):
            action = form.get('action', '')
            if action:
                form_emails = extract_emails_from_text(action, domain)
                emails.update(form_emails)
        
        return emails
        
    except Exception as e:
        logger.error(f"Error in scrape_with_selenium for {url}: {str(e)}")
        return set()

def save_scraping_result(domain, result):
    """保存抓取结果到文件，使用更好的组织结构"""
    try:
        # 创建主结果目录
        base_dir = 'scraping_results'
        if not os.path.exists(base_dir):
            os.makedirs(base_dir)
        
        # 为每个域名创建子目录
        domain_dir = os.path.join(base_dir, domain)
        if not os.path.exists(domain_dir):
            os.makedirs(domain_dir)
        
        # 生成时间戳
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 创建完整的结果数据
        full_result = {
            'metadata': {
                'domain': domain,
                'timestamp': timestamp,
                'scraping_date': datetime.now().strftime('%Y-%m-%d'),
                'scraping_time': datetime.now().strftime('%H:%M:%S'),
                'total_emails_found': len(result.get('emails', [])),
                'pages_scanned': result.get('pages_scanned', 0),
                'success': 'error' not in result,
                'error_message': result.get('error', None)
            },
            'scraping_results': {
                'emails': result.get('emails', []),
                'pages_scanned': result.get('pages_scanned', 0),
                'total_progress': result.get('total_progress', 0)
            },
            'analysis': {
                'manual_guide': result.get('manual_guide', {}),
                'analysis_report': result.get('analysis_report', {})
            }
        }
        
        # 创建两个文件：一个详细的和一个简化的
        
        # 1. 详细结果文件
        detailed_filename = os.path.join(domain_dir, f"{timestamp}_detailed.json")
        with open(detailed_filename, 'w', encoding='utf-8') as f:
            json.dump(full_result, f, ensure_ascii=False, indent=4)
        
        # 2. 简化结果文件（只包含关键信息）
        summary_filename = os.path.join(domain_dir, f"{timestamp}_summary.json")
        summary_result = {
            'domain': domain,
            'timestamp': timestamp,
            'total_emails': len(result.get('emails', [])),
            'emails': result.get('emails', []),
            'success': 'error' not in result,
            'error_message': result.get('error', None)
        }
        with open(summary_filename, 'w', encoding='utf-8') as f:
            json.dump(summary_result, f, ensure_ascii=False, indent=4)
        
        # 3. 创建或更新最新结果的符号链接
        latest_detailed = os.path.join(domain_dir, 'latest_detailed.json')
        latest_summary = os.path.join(domain_dir, 'latest_summary.json')
        
        # Windows系统使用复制而不是符号链接
        if os.name == 'nt':  # Windows
            if os.path.exists(latest_detailed):
                os.remove(latest_detailed)
            if os.path.exists(latest_summary):
                os.remove(latest_summary)
            with open(detailed_filename, 'r', encoding='utf-8') as src, \
                 open(latest_detailed, 'w', encoding='utf-8') as dst:
                json.dump(json.load(src), dst, ensure_ascii=False, indent=4)
            with open(summary_filename, 'r', encoding='utf-8') as src, \
                 open(latest_summary, 'w', encoding='utf-8') as dst:
                json.dump(json.load(src), dst, ensure_ascii=False, indent=4)
        else:  # Linux/Unix
            if os.path.exists(latest_detailed):
                os.remove(latest_detailed)
            if os.path.exists(latest_summary):
                os.remove(latest_summary)
            os.symlink(os.path.basename(detailed_filename), latest_detailed)
            os.symlink(os.path.basename(summary_filename), latest_summary)
        
        # 4. 创建或更新索引文件
        index_file = os.path.join(domain_dir, 'scraping_history.json')
        history_entry = {
            'timestamp': timestamp,
            'date': datetime.now().strftime('%Y-%m-%d'),
            'time': datetime.now().strftime('%H:%M:%S'),
            'total_emails': len(result.get('emails', [])),
            'success': 'error' not in result,
            'detailed_file': os.path.basename(detailed_filename),
            'summary_file': os.path.basename(summary_filename)
        }
        
        if os.path.exists(index_file):
            with open(index_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
        else:
            history = {'domain': domain, 'scraping_history': []}
        
        history['scraping_history'].append(history_entry)
        history['scraping_history'].sort(key=lambda x: x['timestamp'], reverse=True)
        
        with open(index_file, 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=4)
            
        logger.info(f"Results saved for {domain}:")
        logger.info(f"- Detailed results: {detailed_filename}")
        logger.info(f"- Summary results: {summary_filename}")
        logger.info(f"- History updated: {index_file}")
        
        return {
            'detailed_file': detailed_filename,
            'summary_file': summary_filename,
            'index_file': index_file
        }
        
    except Exception as e:
        logger.error(f"Error saving results for {domain}: {str(e)}")
        return None

def load_previous_results(domain):
    """加载之前的抓取结果"""
    try:
        base_dir = 'scraping_results'
        domain_dir = os.path.join(base_dir, domain)
        
        if not os.path.exists(domain_dir):
            return None
        
        # 首先尝试读取最新结果文件
        latest_detailed = os.path.join(domain_dir, 'latest_detailed.json')
        if os.path.exists(latest_detailed):
            with open(latest_detailed, 'r', encoding='utf-8') as f:
                result = json.load(f)
                logger.info(f"Loaded latest results for {domain} from {latest_detailed}")
                return result
        
        # 如果没有最新结果文件，查找最新的时间戳文件
        detailed_files = [f for f in os.listdir(domain_dir) if f.endswith('_detailed.json')]
        if not detailed_files:
            return None
        
        latest_file = sorted(detailed_files)[-1]
        with open(os.path.join(domain_dir, latest_file), 'r', encoding='utf-8') as f:
            result = json.load(f)
            logger.info(f"Loaded results for {domain} from {latest_file}")
            return result
            
    except Exception as e:
        logger.error(f"Error loading previous results for {domain}: {str(e)}")
        return None

def save_results_to_csv(domain, emails):
    """保存结果到CSV文件，格式：域名(不带.com), 完整邮箱"""
    try:
        # 统一导出目录
        exports_dir = 'exports'
        os.makedirs(exports_dir, exist_ok=True)

        # 文件名：时间戳 + latest 副本，方便用户下载
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        csv_timestamped = os.path.join(exports_dir, f'email_results_{timestamp}.csv')
        csv_latest = os.path.join(exports_dir, 'latest_results.csv')

        # 处理域名（去掉.com等后缀）
        clean_domain = domain.replace('.com', '').replace('.org', '').replace('.net', '').replace('.edu', '').replace('.gov', '')

        # 读取现有的“最新”CSV文件（如果存在）
        existing_data = {}
        if os.path.exists(csv_latest):
            with open(csv_latest, 'r', encoding='utf-8', newline='') as f:
                reader = csv.reader(f)
                for row in reader:
                    if len(row) >= 2 and row[0] != 'Domain':
                        existing_data[row[0]] = row[1]  # 域名 -> 邮箱

        # 更新数据
        for email in emails:
            existing_data[clean_domain] = email

        # 写入时间戳文件
        with open(csv_timestamped, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Domain', 'Email'])
            for domain_name, email in existing_data.items():
                writer.writerow([domain_name, email])

        # 写入最新文件副本
        with open(csv_latest, 'w', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['Domain', 'Email'])
            for domain_name, email in existing_data.items():
                writer.writerow([domain_name, email])

        logger.info(f"Results saved to CSV: {csv_timestamped} (latest copy: {csv_latest})")
        return csv_latest

    except Exception as e:
        logger.error(f"Error saving CSV results for {domain}: {str(e)}")
        return None

def load_results_from_csv():
    """从CSV文件加载现有结果"""
    try:
        csv_filename = os.path.join('exports', 'latest_results.csv')
        if not os.path.exists(csv_filename):
            return {}
        
        results = {}
        with open(csv_filename, 'r', encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            for row in reader:
                domain = row['Domain']
                email = row['Email']
                if domain not in results:
                    results[domain] = []
                results[domain].append(email)
        
        return results
        
    except Exception as e:
        logger.error(f"Error loading CSV results: {str(e)}")
        return {}


def scrape_with_undetected_chrome(domain, max_pages=500):
    """使用多种方法进行综合邮箱抓取 - 最终优化版本"""
    driver = None
    try:
        domain = domain.strip().lower()
        if not domain:
            return []
            
        # 注释掉CSV和历史结果检查，强制重新抓取所有页面
        # 如果需要使用缓存，可以取消注释以下代码
        # existing_csv_results = load_results_from_csv()
        # clean_domain = domain.replace('.com', '').replace('.org', '').replace('.net', '').replace('.edu', '').replace('.gov', '')
        # if clean_domain in existing_csv_results:
        #     existing_emails = existing_csv_results[clean_domain]
        #     send_progress_update(...)
        #     return {'emails': existing_emails, 'from_csv': True}
        # previous_results = load_previous_results(domain)
        # if previous_results:
        #     ...
            
        # 发送初始状态
        send_progress_update(
            domain=domain,
            status='初始化中',
            stage='initializing',
            stage_progress=0,
            details={'message': '正在初始化抓取过程...'}
        )
        
        # 初始化数据结构
        found_emails = set()
        pages_scraped = 0
        total_progress = 0
        
        # 1. 检查常见邮箱模式 (5% 的总进度)
        send_progress_update(
            domain=domain,
            status='检查常见邮箱模式',
            stage='checking_common',
            stage_progress=0,
            details={'message': '正在检查常见邮箱模式...'}
        )
        
        common_emails = check_common_email_patterns(domain)
        found_emails.update(common_emails)
        total_progress = 5
        
        send_progress_update(
            domain=domain,
            status='检查常见邮箱模式',
            stage='checking_common',
            stage_progress=100,
            result={'emails': list(found_emails)},
            details={'found': len(common_emails)}
        )
        
        # 2. 使用专业工具搜索 (30% 的总进度)
        hunter_api_key, snov_client_id, snov_client_secret = get_api_keys()
        
        if hunter_api_key:
            send_progress_update(
                domain=domain,
                status='使用Hunter.io搜索',
                stage='hunter_io',
                stage_progress=0,
                details={'message': '正在使用Hunter.io搜索...'}
            )
            
            hunter_emails = search_with_hunter_io(domain, hunter_api_key)
            found_emails.update(hunter_emails)
            total_progress = 20
            
            send_progress_update(
                domain=domain,
                status='Hunter.io搜索完成',
                stage='hunter_io',
                stage_progress=100,
                result={'emails': list(found_emails)},
                details={'found': len(hunter_emails)}
            )
        
        if snov_client_id and snov_client_secret:
            send_progress_update(
                domain=domain,
                status='使用Snov.io搜索',
                stage='snov_io',
                stage_progress=0,
                details={'message': '正在使用Snov.io搜索...'}
            )
            
            snov_emails = search_with_snov_io(domain, snov_client_id, snov_client_secret)
            found_emails.update(snov_emails)
            total_progress = 35
            
            send_progress_update(
                domain=domain,
                status='Snov.io搜索完成',
                stage='snov_io',
                stage_progress=100,
                result={'emails': list(found_emails)},
                details={'found': len(snov_emails)}
            )
        
        # 3. 进行Google Dorking搜索 (20% 的总进度)
        send_progress_update(
            domain=domain,
            status='Google Dorking搜索',
            stage='google_dork',
            stage_progress=0,
            details={'message': '正在进行Google搜索...'}
        )
        
        google_emails = google_dork_search(domain)
        found_emails.update(google_emails)
        total_progress = 55
        
        send_progress_update(
            domain=domain,
            status='Google搜索完成',
            stage='google_dork',
            stage_progress=100,
            result={'emails': list(found_emails)},
            details={'found': len(google_emails)}
        )
        
        # 4. 进行直接网站抓取 (45% 的总进度)
        try:
            send_progress_update(
                domain=domain,
                status='准备网站抓取',
                stage='website_scan',
                stage_progress=0,
                details={'message': '正在初始化浏览器...'}
            )
            
            # 初始化浏览器
            try:
                driver = setup_undetected_driver()
                logger.info(f"Browser initialized successfully for {domain}")
            except Exception as driver_error:
                logger.error(f"Failed to initialize browser for {domain}: {str(driver_error)}")
                raise Exception(f"浏览器初始化失败: {str(driver_error)}")
            
            # 分析网站结构
            send_progress_update(
                domain=domain,
                status='分析网站结构',
                stage='website_scan',
                stage_progress=10,
                details={'message': '正在分析网站结构...'}
            )
            
            try:
                analysis_report = analyze_website_structure(domain, driver)
                logger.info(f"Website structure analyzed for {domain}")
            except Exception as analysis_error:
                logger.warning(f"Website structure analysis failed for {domain}: {str(analysis_error)}")
                # 即使分析失败，也继续抓取，使用空的分析报告
                analysis_report = {
                    'important_pages': {},
                    'suggestions': [f'网站结构分析失败: {str(analysis_error)}'],
                    'manual_check_needed': True
                }
            
            # 初始化URL队列
            base_url = f"https://{domain}" if not domain.startswith(('http://', 'https://')) else domain
            urls_to_visit = deque([base_url])
            priority_queue = deque()
            
            # 1. 尝试从 sitemap.xml 获取所有页面
            sitemap_urls = discover_urls_from_sitemap(base_url)
            for sitemap_url in sitemap_urls:
                if sitemap_url not in urls_to_visit:
                    if is_priority_url(sitemap_url):
                        priority_queue.append(sitemap_url)
                    else:
                        urls_to_visit.append(sitemap_url)
            
            # 2. 将重要页面添加到优先队列
            for page_type, info in analysis_report['important_pages'].items():
                for page in info['found_urls']:
                    if page['url'] not in urls_to_visit and page['url'] not in priority_queue:
                        priority_queue.append(page['url'])
            
            total_urls = len(urls_to_visit) + len(priority_queue)
            visited_urls = set()
            
            send_progress_update(
                domain=domain,
                status='开始扫描页面',
                stage='website_scan',
                stage_progress=20,
                details={
                    'message': f'找到 {total_urls} 个页面待扫描',
                    'total_urls': total_urls
                }
            )
            
            while (urls_to_visit or priority_queue) and pages_scraped < max_pages:
                try:
                    current_url = priority_queue.popleft() if priority_queue else urls_to_visit.popleft()
                    current_url = normalize_url(current_url)
                    
                    if current_url in visited_urls:
                        continue
                    
                    visited_urls.add(current_url)
                    pages_scraped += 1
                    
                    # 计算网站扫描阶段的进度
                    scan_progress = min(100, int((pages_scraped / min(max_pages, total_urls)) * 100))
                    total_progress = 55 + int((scan_progress * 45) / 100)  # 55-100%的总进度范围
                    
                    send_progress_update(
                        domain=domain,
                        status='扫描页面',
                        stage='website_scan',
                        stage_progress=scan_progress,
                        result={'emails': list(found_emails)},
                        pages_scanned=pages_scraped,
                        details={
                            'current_url': current_url,
                            'remaining_urls': len(urls_to_visit) + len(priority_queue),
                            'total_progress': total_progress
                        }
                    )
                    
                    # 使用增强的页面抓取函数
                    page_emails = scrape_with_selenium(driver, current_url, domain)
                    found_emails.update(page_emails)
                    
                    if page_emails:
                        send_progress_update(
                            domain=domain,
                            status='发现新邮箱',
                            stage='website_scan',
                            stage_progress=scan_progress,
                            result={'emails': list(found_emails)},
                            pages_scanned=pages_scraped,
                            details={
                                'current_url': current_url,
                                'new_emails_count': len(page_emails),
                                'total_progress': total_progress
                            }
                        )
                    
                    # 获取新的链接（全面发现所有可能的链接）
                    page_source = driver.page_source
                    soup = BeautifulSoup(page_source, 'html.parser')
                    
                    # 1. 从 <a> 标签提取链接
                    for link in soup.find_all('a', href=True):
                        try:
                            href = link['href']
                            absolute_url = urljoin(current_url, href)
                            
                            if not is_valid_url(absolute_url):
                                continue
                            
                            absolute_url = normalize_url(absolute_url)
                            
                            if (absolute_url in visited_urls or 
                                absolute_url in urls_to_visit or 
                                absolute_url in priority_queue):
                                continue
                            
                            if not is_same_domain(absolute_url, domain):
                                continue
                            
                            if is_priority_url(absolute_url):
                                priority_queue.append(absolute_url)
                            else:
                                urls_to_visit.append(absolute_url)
                            
                        except Exception as e:
                            logger.error(f"Error processing link {href}: {str(e)}")
                            continue
                    
                    # 2. 从 <form> 的 action 属性提取链接
                    for form in soup.find_all('form', action=True):
                        try:
                            action = form.get('action', '')
                            if action:
                                absolute_url = urljoin(current_url, action)
                                absolute_url = normalize_url(absolute_url)
                                
                                if (is_valid_url(absolute_url) and 
                                    is_same_domain(absolute_url, domain) and
                                    absolute_url not in visited_urls and
                                    absolute_url not in urls_to_visit and
                                    absolute_url not in priority_queue):
                                    if is_priority_url(absolute_url):
                                        priority_queue.append(absolute_url)
                                    else:
                                        urls_to_visit.append(absolute_url)
                        except:
                            continue
                    
                    # 3. 从 JavaScript 中提取链接（通过执行 JavaScript 获取动态生成的链接）
                    try:
                        js_links = driver.execute_script("""
                            var links = [];
                            // 获取所有链接元素
                            var allLinks = document.querySelectorAll('a[href]');
                            for(var i = 0; i < allLinks.length; i++) {
                                var href = allLinks[i].href;
                                if(href && href.startsWith('http')) {
                                    links.push(href);
                                }
                            }
                            // 获取所有可能的导航链接（包括按钮、div等）
                            var clickableElements = document.querySelectorAll('[onclick], [data-href], [data-url], button[data-link]');
                            for(var i = 0; i < clickableElements.length; i++) {
                                var elem = clickableElements[i];
                                var href = elem.getAttribute('onclick') || 
                                          elem.getAttribute('data-href') || 
                                          elem.getAttribute('data-url') ||
                                          elem.getAttribute('data-link');
                                if(href && (href.includes('http') || href.startsWith('/'))) {
                                    try {
                                        var url = new URL(href, window.location.origin);
                                        links.push(url.href);
                                    } catch(e) {
                                        if(href.startsWith('/')) {
                                            links.push(window.location.origin + href);
                                        }
                                    }
                                }
                            }
                            return Array.from(new Set(links));
                        """)
                        
                        for js_link in js_links:
                            try:
                                absolute_url = normalize_url(js_link)
                                
                                if (is_valid_url(absolute_url) and 
                                    is_same_domain(absolute_url, domain) and
                                    absolute_url not in visited_urls and
                                    absolute_url not in urls_to_visit and
                                    absolute_url not in priority_queue):
                                    if is_priority_url(absolute_url):
                                        priority_queue.append(absolute_url)
                                    else:
                                        urls_to_visit.append(absolute_url)
                            except:
                                continue
                    except Exception as e:
                        logger.debug(f"Error extracting JavaScript links: {str(e)}")
                    
                    # 4. 处理分页链接（常见模式）
                    pagination_patterns = [
                        'page=', 'p=', 'pagenum=', 'pagenumber=', 
                        'offset=', 'start=', 'from=', 'per_page=',
                        '?page', '/page/', '/p/', '/pages/'
                    ]
                    for link in soup.find_all('a', href=True):
                        href = link.get('href', '').lower()
                        if any(pattern in href for pattern in pagination_patterns):
                            try:
                                absolute_url = urljoin(current_url, link['href'])
                                absolute_url = normalize_url(absolute_url)
                                
                                if (is_valid_url(absolute_url) and 
                                    is_same_domain(absolute_url, domain) and
                                    absolute_url not in visited_urls and
                                    absolute_url not in urls_to_visit and
                                    absolute_url not in priority_queue):
                                    urls_to_visit.append(absolute_url)
                            except:
                                continue
                    
                    # 更新总URL数量
                    total_urls = len(urls_to_visit) + len(priority_queue) + len(visited_urls)
                    
                    # 记录发现的链接数量
                    logger.info(f"Page {pages_scraped}: Found {len(urls_to_visit) + len(priority_queue)} new URLs to visit. Total discovered: {total_urls}")
                    
                    # 如果队列为空但还没达到上限，尝试从当前页面发现更多链接
                    if not urls_to_visit and not priority_queue and pages_scraped < max_pages:
                        logger.info(f"Queue empty after {pages_scraped} pages. Attempting to discover more links...")
                        # 再次滚动页面，触发懒加载
                        try:
                            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                            time.sleep(2)
                            driver.execute_script("window.scrollTo(0, 0);")
                            time.sleep(1)
                            # 重新解析页面获取新链接
                            page_source = driver.page_source
                            soup = BeautifulSoup(page_source, 'html.parser')
                            for link in soup.find_all('a', href=True):
                                try:
                                    href = link['href']
                                    absolute_url = urljoin(current_url, href)
                                    absolute_url = normalize_url(absolute_url)
                                    if (is_valid_url(absolute_url) and 
                                        is_same_domain(absolute_url, domain) and
                                        absolute_url not in visited_urls and
                                        absolute_url not in urls_to_visit and
                                        absolute_url not in priority_queue):
                                        if is_priority_url(absolute_url):
                                            priority_queue.append(absolute_url)
                                        else:
                                            urls_to_visit.append(absolute_url)
                                except:
                                    continue
                        except:
                            pass
                    
                except Exception as e:
                    logger.error(f"Error processing page: {str(e)}")
                    continue
            
            # 生成最终报告
            manual_guide = generate_manual_check_guide(domain, found_emails, analysis_report)
            
            final_result = {
                'emails': list(found_emails),
                'manual_guide': manual_guide,
                'analysis_report': analysis_report,
                'pages_scanned': pages_scraped,
                'total_progress': 100
            }
            
            # 保存结果到CSV
            csv_file = save_results_to_csv(domain, found_emails)
            if csv_file:
                final_result['csv_file'] = csv_file
            
            # 保存详细结果
            saved_files = save_scraping_result(domain, final_result)
            if saved_files:
                final_result['saved_files'] = saved_files
            
            send_progress_update(
                domain=domain,
                status='完成',
                stage='completed',
                stage_progress=100,
                result=final_result,
                pages_scanned=pages_scraped,
                details={
                    'total_emails': len(found_emails),
                    'total_pages': pages_scraped,
                    'message': '抓取完成',
                    'csv_file': csv_file if csv_file else None
                }
            )
            
            return final_result
            
        except Exception as e:
            error_message = str(e)
            logger.error(f"Error during website scraping for {domain}: {error_message}")
            logger.error(f"Error type: {type(e).__name__}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            
            # 尝试至少抓取首页
            homepage_scraped = False
            if driver:
                try:
                    send_progress_update(
                        domain=domain,
                        status='尝试抓取首页',
                        stage='website_scan',
                        stage_progress=50,
                        details={'message': '网站抓取失败，尝试至少抓取首页...'}
                    )
                    base_url = f"https://{domain}" if not domain.startswith(('http://', 'https://')) else domain
                    homepage_emails = scrape_with_selenium(driver, base_url, domain)
                    found_emails.update(homepage_emails)
                    homepage_scraped = True
                    pages_scraped = 1
                    logger.info(f"Successfully scraped homepage for {domain}, found {len(homepage_emails)} emails")
                except Exception as homepage_error:
                    logger.error(f"Failed to scrape homepage: {str(homepage_error)}")
            
            # 即使网站抓取失败，也返回已经找到的结果
            final_result = {
                'emails': list(found_emails),
                'manual_guide': generate_manual_check_guide(domain, found_emails, {}),
                'analysis_report': {},
                'pages_scanned': pages_scraped if homepage_scraped else 0,
                'total_progress': 100,
                'warning': f'网站抓取失败: {error_message}',
                'error_details': {
                    'error_type': type(e).__name__,
                    'error_message': error_message,
                    'homepage_scraped': homepage_scraped
                }
            }
            
            # 保存结果到CSV
            csv_file = save_results_to_csv(domain, found_emails)
            if csv_file:
                final_result['csv_file'] = csv_file
            
            # 保存详细结果
            saved_files = save_scraping_result(domain, final_result)
            if saved_files:
                final_result['saved_files'] = saved_files
            
            status_msg = '完成（部分功能）' if homepage_scraped else '失败'
            send_progress_update(
                domain=domain,
                status=status_msg,
                stage='completed' if homepage_scraped else 'error',
                stage_progress=100,
                result=final_result,
                pages_scanned=pages_scraped if homepage_scraped else 0,
                details={
                    'total_emails': len(found_emails),
                    'total_pages': pages_scraped if homepage_scraped else 0,
                    'message': f'抓取完成（网站扫描失败: {error_message}）' if not homepage_scraped else f'抓取完成（仅抓取首页，网站扫描失败: {error_message}）',
                    'error': error_message,
                    'csv_file': csv_file if csv_file else None
                }
            )
            
            return final_result
            
    except Exception as e:
        logger.error(f"Error in scrape_with_undetected_chrome for {domain}: {str(e)}")
        error_result = {
            'emails': list(found_emails),
            'error': str(e),
            'total_progress': total_progress
        }
        
        # 即使出错也保存已经找到的结果到CSV
        if found_emails:
            csv_file = save_results_to_csv(domain, found_emails)
            if csv_file:
                error_result['csv_file'] = csv_file
        
        # 保存详细结果
        saved_files = save_scraping_result(domain, error_result)
        if saved_files:
            error_result['saved_files'] = saved_files
        
        send_progress_update(
            domain=domain,
            status='失败',
            stage='error',
            stage_progress=100,
            result=error_result,
            pages_scanned=pages_scraped,
            details={
                'error': str(e),
                'csv_file': csv_file if 'csv_file' in error_result else None
            }
        )
        return error_result
        
    finally:
        if driver:
            try:
                if hasattr(driver, 'service') and driver.service.process:
                    pid = driver.service.process.pid
                driver.quit()
                if pid:
                    kill_process_tree(pid)
                logger.info("Browser resources cleaned up successfully")
            except Exception as e:
                logger.error(f"Error cleaning up browser resources: {str(e)}")

def is_valid_url(url):
    """检查URL是否有效"""
    try:
        parsed = urlparse(url)
        return bool(parsed.netloc) and parsed.scheme in ('http', 'https')
    except:
        return False

def is_same_domain(url, domain):
    """检查URL是否属于同一域名"""
    try:
        url_domain = urlparse(url).netloc.lower()
        main_domain = domain.lower()
        return url_domain == main_domain or url_domain.endswith('.' + main_domain)
    except:
        return False

def normalize_url(url):
    """规范化URL"""
    try:
        url = unquote(url)
        parsed = urlparse(url)
        normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        if normalized != f"{parsed.scheme}://{parsed.netloc}/":
            normalized = normalized.rstrip('/')
        return normalized
    except:
        return url

def discover_urls_from_sitemap(base_url):
    """从 sitemap.xml 发现所有页面URL"""
    urls = []
    try:
        # 尝试常见的 sitemap 位置
        sitemap_locations = [
            f"{base_url}/sitemap.xml",
            f"{base_url}/sitemap_index.xml",
            f"{base_url}/sitemaps.xml",
            f"{base_url}/sitemap1.xml",
            f"{base_url}/robots.txt"  # robots.txt 可能包含 sitemap 位置
        ]
        
        for sitemap_url in sitemap_locations:
            try:
                response = requests.get(sitemap_url, timeout=10, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                })
                if response.status_code == 200:
                    content = response.text
                    
                    # 如果是 robots.txt，查找 sitemap 声明
                    if 'robots.txt' in sitemap_url:
                        for line in content.split('\n'):
                            if line.lower().startswith('sitemap:'):
                                sitemap_path = line.split(':', 1)[1].strip()
                                if sitemap_path.startswith('http'):
                                    sitemap_urls = discover_urls_from_sitemap(sitemap_path)
                                    urls.extend(sitemap_urls)
                    
                    # 解析 sitemap.xml
                    if '<?xml' in content or '<urlset' in content or '<sitemapindex' in content:
                        # 使用正则表达式提取所有 <loc> 标签中的URL
                        loc_pattern = r'<loc>(.*?)</loc>'
                        found_urls = re.findall(loc_pattern, content, re.IGNORECASE)
                        urls.extend(found_urls)
                        
                        # 如果是 sitemap index，递归获取所有子 sitemap
                        if '<sitemapindex' in content:
                            for sub_sitemap_url in found_urls:
                                sub_urls = discover_urls_from_sitemap(sub_sitemap_url)
                                urls.extend(sub_urls)
                        
                        logger.info(f"Found {len(found_urls)} URLs from {sitemap_url}")
                        break  # 找到有效的 sitemap 后停止
            except Exception as e:
                logger.debug(f"Error accessing {sitemap_url}: {str(e)}")
                continue
        
        # 去重并返回
        return list(set(urls))
    except Exception as e:
        logger.debug(f"Error discovering URLs from sitemap: {str(e)}")
        return []

def is_priority_url(url):
    """检查是否为优先级URL"""
    priority_patterns = [
        'contact', 'about', 'team', 'staff', 'people',
        'support', 'help', 'service', 'company',
        'department', 'directory', 'faculty', 'employee',
        'kontakt', 'kontact', 'connect', 'reach-us',
        'get-in-touch', 'mail', 'email', 'contact-us',
        'about-us', 'our-team', 'meet-the-team', 'careers',
        'leadership', 'management', 'board', 'executive',
        'office', 'location', 'address', 'headquarters'
    ]
    url_lower = url.lower()
    return any(pattern in url_lower for pattern in priority_patterns)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/scrape', methods=['POST'])
def scrape():
    try:
        data = request.get_json()
        domains = data.get('domains', [])
        
        if not domains:
            return jsonify({'error': '请提供至少一个域名'}), 400

        def generate():
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                future_to_domain = {
                    executor.submit(scrape_with_undetected_chrome, domain): domain 
                    for domain in domains
                }
                
                def process_queue():
                    while True:
                        try:
                            update = progress_queue.get_nowait()
                            logger.debug(f"Sending update to client: {update}")  # 添加调试日志
                            yield update
                        except queue.Empty:
                            if all(future.done() for future in future_to_domain):
                                break
                            time.sleep(0.1)
                
                # 处理完成的任务
                for future in concurrent.futures.as_completed(future_to_domain):
                    domain = future_to_domain[future]
                    try:
                        result = future.result()
                        logger.info(f"Task completed for {domain}")  # 添加调试日志
                    except Exception as e:
                        logger.error(f"Error processing {domain}: {str(e)}")
                        send_progress_update(domain, '失败', {'error': str(e)}, 0)
                
                # 处理剩余的进度更新
                for update in process_queue():
                    yield update

        return Response(stream_with_context(generate()), mimetype='text/event-stream')

    except Exception as e:
        logger.error(f"Error in /scrape endpoint: {str(e)}")
        return jsonify({'error': str(e)}), 500

# 创建配置文件模板
def create_config_template():
    """创建配置文件模板"""
    config_template = {
        "hunter_api_key": "your_hunter_io_api_key_here",
        "snov_client_id": "your_snov_io_client_id_here",
        "snov_client_secret": "your_snov_io_client_secret_here"
    }
    
    try:
        with open('config.json.template', 'w') as f:
            json.dump(config_template, f, indent=4)
        logger.info("Created config template file: config.json.template")
    except Exception as e:
        logger.error(f"Error creating config template: {str(e)}")

# 在应用启动时创建配置模板
if __name__ == '__main__':
    create_config_template()
    app.run(host='0.0.0.0', port=5000, debug=True) 