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
from urllib.parse import urljoin, urlparse, unquote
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
from urllib.parse import quote
from datetime import datetime
import csv
from io import BytesIO

app = Flask(__name__)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建一个线程安全的队列来存储进度更新
progress_queue = queue.Queue()


def clear_progress_queue():
    """清空进度队列，避免历史数据干扰新任务"""
    try:
        while not progress_queue.empty():
            progress_queue.get_nowait()
    except Exception:
        logger.debug("Progress queue already empty")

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
    """配置并初始化 undetected-chromedriver"""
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
        
        # 启用性能日志以拦截网络请求
        options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
        
        # 添加实验性选项以更好地模拟真实浏览器
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # 添加更多反检测参数
        options.add_argument('--disable-web-security')
        options.add_argument('--allow-running-insecure-content')
        options.add_argument('--disable-features=IsolateOrigins,site-per-process')
        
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
        
        # 创建 undetected-chromedriver 实例
        # 智能ChromeDriver版本管理
        try:
            # 首先尝试使用webdriver-manager
            from webdriver_manager.chrome import ChromeDriverManager
            from selenium.webdriver.chrome.service import Service
            service = Service(ChromeDriverManager().install())
            driver = uc.Chrome(service=service, options=options)
        except Exception as e:
            logger.warning(f"WebDriver Manager failed: {e}")
            # 回退到直接使用Chrome
            driver = uc.Chrome(options=options)
        
        # 设置页面加载超时
        driver.set_page_load_timeout(30)
        driver.set_script_timeout(30)
        
        # 随机设置窗口位置
        driver.set_window_position(random.randint(0, 100), random.randint(0, 100))
        
        # 执行反检测脚本
        try:
            driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                'source': '''
                    Object.defineProperty(navigator, 'webdriver', {
                        get: () => undefined
                    });
                    window.navigator.chrome = {
                        runtime: {}
                    };
                    Object.defineProperty(navigator, 'plugins', {
                        get: () => [1, 2, 3, 4, 5]
                    });
                    Object.defineProperty(navigator, 'languages', {
                        get: () => ['en-US', 'en']
                    });
                '''
            })
        except Exception as e:
            logger.debug(f"Could not add anti-detection script: {str(e)}")
        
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
    """使用增强的模式提取邮箱地址 - 支持多种编码和混淆格式"""
    try:
        emails = set()
        
        # 1. 标准邮箱模式（增强版，支持更多字符）
        standard_pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
        emails.update(re.findall(standard_pattern, text))
        
        # 2. 处理HTML编码的邮箱（扩展更多编码格式）
        decoded_text = text
        # HTML实体编码
        html_entities = {
            '&nbsp;': ' ', '&amp;': '&', '&#64;': '@', '&#x40;': '@',
            '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'",
            '&apos;': "'", '&#x27;': "'"
        }
        for entity, char in html_entities.items():
            decoded_text = decoded_text.replace(entity, char)
        
        # 混淆格式替换
        decoded_text = decoded_text.replace('[at]', '@').replace('(at)', '@').replace('{at}', '@')
        decoded_text = decoded_text.replace(' at ', '@').replace(' AT ', '@')
        decoded_text = decoded_text.replace('[dot]', '.').replace('(dot)', '.').replace('{dot}', '.')
        decoded_text = decoded_text.replace(' dot ', '.').replace(' DOT ', '.')
        decoded_text = decoded_text.replace(' [AT] ', '@').replace(' (AT) ', '@')
        
        emails.update(re.findall(standard_pattern, decoded_text))
        
        # 3. Base64编码的邮箱（尝试解码）
        try:
            import base64
            base64_pattern = r'[A-Za-z0-9+/]{20,}={0,2}'
            for match in re.finditer(base64_pattern, text):
                try:
                    decoded = base64.b64decode(match.group(0) + '==').decode('utf-8', errors='ignore')
                    decoded_emails = extract_emails_from_text(decoded, domain)
                    emails.update(decoded_emails)
                except:
                    pass
        except ImportError:
            pass
        
        # 4. URL编码（多次解码）
        url_encoded_text = text
        for _ in range(3):  # 支持多层编码
            try:
                decoded = unquote(url_encoded_text)
                if decoded == url_encoded_text:
                    break
                url_encoded_text = decoded
                emails.update(re.findall(standard_pattern, decoded))
            except:
                break
        
        # 5. Unicode编码格式
        unicode_patterns = [
            r'&#\d+;',  # 数字实体
            r'&#x[0-9a-fA-F]+;',  # 十六进制实体
            r'\\u[0-9a-fA-F]{4}',  # Unicode转义
        ]
        for pattern in unicode_patterns:
            for match in re.finditer(pattern, text):
                try:
                    if pattern.startswith('&#x'):
                        char_code = int(match.group(0)[3:-1], 16)
                    elif pattern.startswith('\\u'):
                        char_code = int(match.group(0)[2:], 16)
                    else:
                        char_code = int(match.group(0)[2:-1])
                    decoded_char = chr(char_code)
                    decoded_text = text.replace(match.group(0), decoded_char)
                    emails.update(re.findall(standard_pattern, decoded_text))
                except:
                    pass
        
        # 6. 查找混淆的邮箱格式（扩展更多模式）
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
            r'(?:email|mail|contact|e-mail|e_mail):\s*([a-zA-Z0-9._%+-]+)\s*(?:@|at|\[at\]|\(at\))\s*([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})',
            # 反转格式：moc.elpmaxe@eman
            r'([a-zA-Z]{2,}\.[a-zA-Z0-9.-]+)@([a-zA-Z0-9._%+-]+)',
            # 空格替换格式：name @ domain . com
            r'([a-zA-Z0-9._%+-]+)\s*@\s*([a-zA-Z0-9.-]+)\s*\.\s*([a-zA-Z]{2,})',
            # 斜杠分隔：name/at/domain/dot/com
            r'([a-zA-Z0-9._%+-]+)\s*[/\\]\s*(?:at|@)\s*[/\\]\s*([a-zA-Z0-9.-]+)\s*[/\\]\s*(?:dot|\.)\s*[/\\]\s*([a-zA-Z]{2,})',
        ]
        
        for pattern in obfuscated_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                try:
                    if len(match.groups()) == 2:
                        email = f"{match.group(1)}@{match.group(2)}"
                    elif len(match.groups()) == 3:
                        email = f"{match.group(1)}@{match.group(2)}.{match.group(3)}"
                    else:
                        continue
                    emails.add(email)
                except:
                    continue
        
        # 7. 处理反转的邮箱（某些网站会反转显示）
        reversed_pattern = r'([a-zA-Z]{2,}\.[a-zA-Z0-9.-]+)@([a-zA-Z0-9._%+-]+)'
        for match in re.finditer(reversed_pattern, text):
            try:
                # 反转回来
                reversed_email = f"{match.group(2)}@{match.group(1)}"
                emails.add(reversed_email)
            except:
                pass
        
        # 8. 过滤并验证邮箱
        valid_emails = set()
        for email in emails:
            email = email.strip().lower()
            # 清理常见的无效字符
            email = email.replace('mailto:', '').replace('MAILTO:', '')
            email = email.split('?')[0].split('#')[0].split('&')[0]  # 移除查询参数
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
            if not script:
                continue
                
            # 1. 查找标准邮箱模式
            standard_emails = extract_emails_from_text(script, domain)
            emails.update(standard_emails)
            
            # 2. 查找可能包含邮箱的变量赋值（多种格式）
            patterns = [
                # var email = "name" + "@" + "domain.com"
                r'(?:var|let|const)\s+\w+\s*=\s*[\'"]([^\'"]*)[\'"]\s*\+?\s*[\'"]?@[\'"]?\s*\+?\s*[\'"]([^\'"]*)[\'"]',
                # email = "name" + "@" + "domain.com"
                r'\w+\s*=\s*[\'"]([^\'"]*)[\'"]\s*\+?\s*[\'"]?@[\'"]?\s*\+?\s*[\'"]([^\'"]*)[\'"]',
                # email: "name@domain.com"
                r'(?:email|mail|contact|e-mail)\s*[:=]\s*[\'"]([^\'"]+@[^\'"]+)[\'"]',
                # "name@domain.com"
                r'[\'"]([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})[\'"]',
                # String.fromCharCode混淆
                r'String\.fromCharCode\([^)]+\)',
            ]
            
            for pattern in patterns:
                matches = re.finditer(pattern, script, re.IGNORECASE | re.MULTILINE)
                for match in matches:
                    if len(match.groups()) == 2:
                        email = f"{match.group(1)}@{match.group(2)}"
                        if is_valid_email(email, domain):
                            emails.add(email)
                    elif len(match.groups()) == 1:
                        email = match.group(1)
                        if is_valid_email(email, domain):
                            emails.add(email)
            
            # 3. 查找window对象中的邮箱
            window_patterns = [
                r'window\.\w+\.email\s*=\s*[\'"]([^\'"]+@[^\'"]+)[\'"]',
                r'window\.\w+\.mail\s*=\s*[\'"]([^\'"]+@[^\'"]+)[\'"]',
            ]
            for pattern in window_patterns:
                matches = re.finditer(pattern, script, re.IGNORECASE)
                for match in matches:
                    if match.groups():
                        email = match.group(1)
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
    """检查常见的邮箱模式 - 扩展版，增加更多常见模式"""
    common_patterns = [
        # 基础联系邮箱
        f"info@{domain}",
        f"contact@{domain}",
        f"support@{domain}",
        f"help@{domain}",
        f"hello@{domain}",
        f"inquiries@{domain}",
        f"feedback@{domain}",
        # 媒体和公关
        f"press@{domain}",
        f"media@{domain}",
        f"pr@{domain}",
        f"news@{domain}",
        f"newsletter@{domain}",
        # 商业相关
        f"sales@{domain}",
        f"marketing@{domain}",
        f"business@{domain}",
        f"partnership@{domain}",
        f"investor@{domain}",
        # 技术和管理
        f"webmaster@{domain}",
        f"admin@{domain}",
        f"administrator@{domain}",
        f"tech@{domain}",
        f"it@{domain}",
        # 其他常见
        f"office@{domain}",
        f"general@{domain}",
        f"team@{domain}",
        f"careers@{domain}",
        f"jobs@{domain}",
        f"hr@{domain}",
        f"legal@{domain}",
        f"compliance@{domain}",
        f"security@{domain}",
        f"abuse@{domain}",
        f"postmaster@{domain}",
        f"hostmaster@{domain}",
        f"noreply@{domain}",
        f"no-reply@{domain}"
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
        email = email.lower().strip()
        domain = domain.lower().strip()
        
        # 基本格式检查
        if not email or not domain:
            return False
        
        # 排除明显的无效邮箱（但允许某些常见邮箱如noreply等，如果它们匹配域名）
        invalid_patterns = [
            'example.com', 'test.com', 'sample.com', 'demo.com',
            'anonymous@', 'username@', 'user.name@', 'email@example'
        ]
        
        # 只有在不匹配目标域名时才排除这些模式
        if any(pattern in email for pattern in invalid_patterns):
            if not email.endswith('@' + domain):
                return False
            
        # 检查基本格式（更宽松的验证）
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if not re.match(email_pattern, email):
            return False
        
        # 检查邮箱长度（避免过长的无效邮箱）
        if len(email) > 254:  # RFC 5321规定的最大长度
            return False
        
        # 检查域名匹配（更宽松的匹配，包括子域名和相关域名）
        email_domain = email.split('@')[1] if '@' in email else ''
        
        # 直接匹配目标域名
        if email.endswith('@' + domain):
            return True
        
        # 子域名匹配
        if email_domain.endswith('.' + domain):
            return True
        
        # 常见邮箱子域名
        common_subdomains = [
            f'mail.{domain}', f'email.{domain}', 
            f'contact.{domain}', f'info.{domain}',
            f'press.{domain}', f'media.{domain}',
            f'support.{domain}', f'news.{domain}',
            f'smtp.{domain}', f'imap.{domain}',
            f'webmail.{domain}', f'mx.{domain}',
            f'www.{domain}', f'blog.{domain}',
            f'newsletter.{domain}', f'notifications.{domain}'
        ]
        
        if any(email.endswith('@' + subdomain) for subdomain in common_subdomains):
            return True
        
        # 放宽验证：允许相关域名（如 example.co.uk 匹配 example.com）
        # 提取主域名（去掉TLD）
        main_domain_parts = domain.split('.')
        if len(main_domain_parts) >= 2:
            main_name = main_domain_parts[-2]  # 例如 example.com 中的 example
            email_main_parts = email_domain.split('.')
            if len(email_main_parts) >= 2:
                email_main_name = email_main_parts[-2]
                # 如果主域名名称匹配，接受该邮箱（更宽松的策略）
                if main_name == email_main_name and len(main_name) > 2:
                    return True
        
        # 如果域名是主域名的一部分（例如：example.com 匹配 example.com.cn）
        # 但只允许精确匹配或子域名，避免误匹配
        return False
        
    except Exception as e:
        logger.debug(f"Error validating email {email}: {str(e)}")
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
    
    for query_idx, query in enumerate(dork_queries):
        try:
            # 对查询进行编码
            encoded_query = quote(query)
            url = f"https://www.google.com/search?q={encoded_query}&num=100"
            
            # 设置请求头（更真实的浏览器头）
            headers = {
                'User-Agent': ua.random,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Cache-Control': 'max-age=0',
                'Referer': 'https://www.google.com/'
            }
            
            # 发送请求，增加重试机制
            max_retries = 3
            response = None
            for retry in range(max_retries):
                try:
                    response = requests.get(url, headers=headers, timeout=15, allow_redirects=True)
                    if response.status_code == 200:
                        break
                    elif response.status_code == 429:  # Rate limit
                        wait_time = (retry + 1) * 10
                        logger.warning(f"Google rate limit hit, waiting {wait_time} seconds...")
                        time.sleep(wait_time)
                        continue
                    elif response.status_code in [403, 503]:  # Forbidden or Service Unavailable
                        logger.warning(f"Google blocked request (status {response.status_code}), skipping query")
                        break
                except requests.exceptions.RequestException as e:
                    if retry < max_retries - 1:
                        logger.debug(f"Request failed, retrying... ({retry + 1}/{max_retries})")
                        time.sleep(2 * (retry + 1))
                        continue
                    else:
                        logger.error(f"Request failed after {max_retries} retries: {str(e)}")
                        break
            
            if response and response.status_code == 200:
                # 检查是否被重定向到验证页面
                if 'sorry' in response.url.lower() or 'captcha' in response.text.lower():
                    logger.warning("Google detected automated requests, skipping this query")
                    time.sleep(random.uniform(5, 10))
                    continue
                
                # 解析搜索结果
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 提取搜索结果链接（支持多种Google搜索结果格式）
                search_results = soup.find_all('div', class_='g')
                if not search_results:
                    # 尝试其他可能的类名
                    search_results = soup.find_all('div', {'class': re.compile(r'g\b')})
                
                for result in search_results[:20]:  # 限制处理数量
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
                                    pdf_response = requests.get(result_url, headers=headers, timeout=10, stream=True)
                                    if pdf_response.status_code == 200:
                                        # 尝试使用PDF解析库
                                        pdf_emails = set()
                                        try:
                                            # 尝试使用PyPDF2
                                            import PyPDF2
                                            from io import BytesIO
                                            pdf_file = BytesIO(pdf_response.content)
                                            pdf_reader = PyPDF2.PdfReader(pdf_file)
                                            pdf_text = ""
                                            for page in pdf_reader.pages:
                                                pdf_text += page.extract_text() + "\n"
                                            pdf_emails = extract_emails_from_text(pdf_text, domain)
                                        except ImportError:
                                            # 如果没有PyPDF2，尝试使用pdfplumber
                                            try:
                                                import pdfplumber
                                                with pdfplumber.open(BytesIO(pdf_response.content)) as pdf:
                                                    pdf_text = ""
                                                    for page in pdf.pages:
                                                        pdf_text += page.extract_text() + "\n"
                                                pdf_emails = extract_emails_from_text(pdf_text, domain)
                                            except ImportError:
                                                # 如果都没有，尝试从二进制内容中直接搜索邮箱模式
                                                # PDF文件可能包含可读的文本字符串
                                                pdf_content = pdf_response.content.decode('utf-8', errors='ignore')
                                                pdf_emails = extract_emails_from_text(pdf_content, domain)
                                        except Exception as pdf_error:
                                            logger.debug(f"Error parsing PDF with library: {str(pdf_error)}")
                                            # 回退到从二进制内容搜索
                                            try:
                                                pdf_content = pdf_response.content.decode('utf-8', errors='ignore')
                                                pdf_emails = extract_emails_from_text(pdf_content, domain)
                                            except:
                                                pass
                                        
                                        found_emails.update(pdf_emails)
                                        if pdf_emails:
                                            logger.info(f"Found {len(pdf_emails)} emails in PDF: {result_url}")
                                except Exception as e:
                                    logger.debug(f"Error processing PDF {result_url}: {str(e)}")
                            
                    except Exception as e:
                        logger.debug(f"Error processing search result: {str(e)}")
                        continue
            
            # 随机延时，避免被封（根据查询索引增加延时）
            delay = random.uniform(2 + query_idx * 0.5, 5 + query_idx * 0.5)
            time.sleep(delay)
            
        except Exception as e:
            logger.error(f"Error during Google search for query '{query}': {str(e)}")
            # 如果遇到严重错误，增加更长的延时
            time.sleep(random.uniform(5, 10))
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
        driver.execute_script("""
            if (typeof jQuery !== 'undefined') {
                return jQuery.active === 0;
            }
            return true;
        """)
        
        # 等待所有AJAX请求完成
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script("return document.readyState") == "complete"
        )
        
        # 等待一小段时间让动态内容渲染
        time.sleep(random.uniform(0.5, 1.5))
        
        # 检查是否有懒加载内容
        driver.execute_script("""
            // 触发滚动事件，触发懒加载
            window.scrollTo(0, document.body.scrollHeight);
            setTimeout(function() {
                window.scrollTo(0, 0);
            }, 500);
        """)
        time.sleep(random.uniform(0.5, 1.0))
        
    except Exception as e:
        logger.debug(f"Error waiting for dynamic content: {str(e)}")

def extract_emails_from_api_responses(driver, domain):
    """从网络请求中提取邮箱（拦截API响应）"""
    emails = set()
    try:
        # 获取所有网络日志（如果启用）
        logs = driver.get_log('performance')
        for log in logs:
            try:
                message = json.loads(log['message'])
                if message['message']['method'] == 'Network.responseReceived':
                    response = message['message']['params']['response']
                    url = response.get('url', '')
                    # 检查API响应URL
                    if any(keyword in url.lower() for keyword in ['api', 'contact', 'email', 'mail']):
                        try:
                            # 尝试获取响应体（需要启用网络日志）
                            response_body = driver.execute_cdp_cmd('Network.getResponseBody', {
                                'requestId': message['message']['params']['requestId']
                            })
                            if response_body and 'body' in response_body:
                                body_text = response_body['body']
                                api_emails = extract_emails_from_text(body_text, domain)
                                emails.update(api_emails)
                        except:
                            pass
            except:
                continue
    except Exception as e:
        logger.debug(f"Error extracting emails from API responses: {str(e)}")
    return emails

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

def scrape_with_selenium(driver, url, domain):
    """使用Selenium抓取单个页面 - 增强版，支持动态内容和API"""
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
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(random.uniform(1.0, 2.0))
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(random.uniform(0.5, 1.0))
        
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
        for element in soup.find_all(['a', 'div', 'span', 'input', 'meta', 'button', 'form']):
            for attr in ['href', 'data-email', 'value', 'content', 'data-contact', 
                        'data-mail', 'data-address', 'data-info', 'aria-label', 
                        'title', 'placeholder', 'data-href']:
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
        
        # 7. 检查data属性中的邮箱（更全面的搜索）
        for element in soup.find_all(attrs=lambda x: x and any(k.startswith('data-') for k in x.keys())):
            for attr_name, attr_value in element.attrs.items():
                if isinstance(attr_value, str) and ('@' in attr_value or 'mail' in attr_name.lower()):
                    attr_emails = extract_emails_from_text(attr_value, domain)
                    emails.update(attr_emails)
        
        # 8. 从CSS样式中的content属性提取（某些网站使用CSS隐藏邮箱）
        style_elements = soup.find_all('style')
        for style in style_elements:
            if style.string:
                style_emails = extract_emails_from_text(style.string, domain)
                emails.update(style_emails)
        
        # 9. 从iframe中提取（如果可能）
        try:
            iframes = driver.find_elements(By.TAG_NAME, "iframe")
            for iframe in iframes[:3]:  # 限制iframe数量，避免过多
                try:
                    driver.switch_to.frame(iframe)
                    iframe_source = driver.page_source
                    iframe_soup = BeautifulSoup(iframe_source, 'html.parser')
                    iframe_emails = extract_emails_from_text(iframe_soup.get_text(), domain)
                    emails.update(iframe_emails)
                    driver.switch_to.default_content()
                except:
                    driver.switch_to.default_content()
                    continue
        except:
            pass
        
        return emails
        
    except Exception as e:
        logger.error(f"Error in scrape_with_selenium for {url}: {str(e)}")
        return set()

def save_scraping_result(domain, result):
    """准备结果数据供前端下载（不保存到服务器）"""
    try:
        # 生成时间戳
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # 创建完整的结果数据（供前端下载）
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
        
        # 创建简化结果数据
        summary_result = {
            'domain': domain,
            'timestamp': timestamp,
            'total_emails': len(result.get('emails', [])),
            'emails': result.get('emails', []),
            'success': 'error' not in result,
            'error_message': result.get('error', None)
        }
        
        logger.info(f"Results prepared for frontend download for {domain}")
        
        # 返回数据供前端下载，不保存到服务器
        return {
            'detailed_data': full_result,
            'summary_data': summary_result,
            'timestamp': timestamp
        }
        
    except Exception as e:
        logger.error(f"Error preparing results for {domain}: {str(e)}")
        return None

def load_previous_results(domain):
    """加载之前的抓取结果"""
    # 轻量化模式：不再读取磁盘历史
    return None

def save_results_to_csv(domain, emails):
    """准备CSV数据供前端下载（不保存到服务器）"""
    try:
        # 处理域名（去掉.com等后缀）
        clean_domain = domain.replace('.com', '').replace('.org', '').replace('.net', '').replace('.edu', '').replace('.gov', '')
        
        # 准备CSV数据（供前端下载）
        csv_data = []
        for email in emails:
            csv_data.append([clean_domain, email])
        
        logger.info(f"CSV data prepared for frontend download for {domain}")
        return csv_data
        
    except Exception as e:
        logger.error(f"Error preparing CSV data for {domain}: {str(e)}")
        return []

def load_results_from_csv():
    """从CSV文件加载现有结果"""
    # 轻量化模式：不从CSV加载历史
    return {}

def scrape_with_undetected_chrome(domain, max_pages=500):
    """使用多种方法进行综合邮箱抓取 - 增强版，提高抓取数量"""
    driver = None
    try:
        domain = domain.strip().lower()
        if not domain:
            return []
            
        # 轻量化模式：不读取历史文件/CSV，直接开始新抓取
        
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
        total_progress = 0  # 总体进度
        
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
            driver = setup_undetected_driver()
            
            # 分析网站结构
            send_progress_update(
                domain=domain,
                status='分析网站结构',
                stage='website_scan',
                stage_progress=10,
                details={'message': '正在分析网站结构...'}
            )
            
            analysis_report = analyze_website_structure(domain, driver)
            
            # 初始化URL队列
            base_url = f"https://{domain}" if not domain.startswith(('http://', 'https://')) else domain
            urls_to_visit = deque([base_url])
            priority_queue = deque()
            
            # 将重要页面添加到优先队列
            for page_type, info in analysis_report['important_pages'].items():
                for page in info['found_urls']:
                    if page['url'] not in urls_to_visit:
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
                    
                    # 获取新的链接
                    page_source = driver.page_source
                    soup = BeautifulSoup(page_source, 'html.parser')
                    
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
            
            # 准备下载数据（不保存到服务器，供前端下载）
            csv_data = save_results_to_csv(domain, found_emails)
            download_data = save_scraping_result(domain, final_result)
            
            # 将下载数据添加到结果中，供前端使用
            if download_data:
                final_result['download_data'] = download_data
            if csv_data:
                final_result['csv_data'] = csv_data
            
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
                    'message': '抓取完成，数据已准备好供前端下载'
                }
            )
            
            return final_result
            
        except Exception as e:
            logger.error(f"Error during website scraping: {str(e)}")
            raise
            
    except Exception as e:
        logger.error(f"Error in scrape_with_undetected_chrome for {domain}: {str(e)}")
        error_result = {
            'emails': list(found_emails),
            'error': str(e),
            'total_progress': total_progress
        }
        
        # 即使出错也准备已找到的结果供前端下载
        if found_emails:
            csv_data = save_results_to_csv(domain, found_emails)
            download_data = save_scraping_result(domain, error_result)
            if download_data:
                error_result['download_data'] = download_data
            if csv_data:
                error_result['csv_data'] = csv_data
        
        send_progress_update(
            domain=domain,
            status='失败',
            stage='error',
            stage_progress=100,
            result=error_result,
            pages_scanned=pages_scraped,
            details={
                'error': str(e),
                'message': '部分数据已准备好供前端下载' if found_emails else '未找到数据'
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

def is_priority_url(url):
    """检查是否为优先级URL"""
    priority_patterns = [
        'contact', 'about', 'team', 'staff', 'people',
        'support', 'help', 'service', 'company',
        'department', 'directory', 'faculty', 'employee',
        'kontakt', 'kontact', 'connect', 'reach-us',
        'get-in-touch', 'mail', 'email', 'contact-us',
        'about-us', 'our-team', 'meet-the-team', 'careers'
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

        # 去重并清理输入
        domains = list(dict.fromkeys([d.strip() for d in domains if d.strip()]))

        def generate():
            clear_progress_queue()

            # 根据任务量动态调整并发，避免占满资源
            max_workers = max(1, min(4, len(domains)))

            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                # 使用更大的max_pages参数(500页)，提高抓取数量
                future_to_domain = {
                    executor.submit(scrape_with_undetected_chrome, domain, max_pages=500): domain 
                    for domain in domains
                }
                pending_futures = set(future_to_domain.keys())
                last_heartbeat = time.time()
                
                while pending_futures:
                    # 优先推送队列中的实时进度
                    try:
                        update = progress_queue.get(timeout=0.25)
                        logger.debug(f"Sending update to client: {update}")
                        yield update
                    except queue.Empty:
                        pass

                    # 检查已完成任务
                    done, _ = concurrent.futures.wait(
                        pending_futures,
                        timeout=0,
                        return_when=concurrent.futures.FIRST_COMPLETED
                    )
                    for future in list(done):
                        pending_futures.discard(future)
                        domain = future_to_domain.get(future)
                        try:
                            future.result()
                            logger.info(f"Task completed for {domain}")
                        except Exception as e:
                            logger.error(f"Error processing {domain}: {str(e)}")
                            send_progress_update(domain, '失败', {'error': str(e)}, 0)

                    # 心跳，防止长时间无输出导致前端断流
                    if time.time() - last_heartbeat > 10:
                        heartbeat = json.dumps({
                            'type': 'heartbeat',
                            'timestamp': time.strftime('%H:%M:%S')
                        }) + '\n'
                        yield heartbeat
                        last_heartbeat = time.time()

                    if not done and progress_queue.empty():
                        time.sleep(0.1)

                # 处理残留的进度更新
                while not progress_queue.empty():
                    yield progress_queue.get()

                # 通知前端全部完成
                yield json.dumps({
                    'type': 'complete',
                    'timestamp': time.strftime('%H:%M:%S')
                }) + '\n'

        return Response(
            stream_with_context(generate()),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'X-Accel-Buffering': 'no'
            }
        )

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
    # 使用独立端口8888，避免与Flask默认端口5000或其他服务冲突
    app.run(host='0.0.0.0', port=8888, debug=True) 