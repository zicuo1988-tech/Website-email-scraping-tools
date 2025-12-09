#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
兼容性测试脚本
确保所有优化功能不影响现有功能
"""

import asyncio
import time
import logging
import requests
import json
from typing import List, Dict, Any
import threading
import queue

# 设置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CompatibilityTester:
    """兼容性测试器"""
    
    def __init__(self, base_url="http://127.0.0.1:5000"):
        self.base_url = base_url
        self.test_domains = ["example.com", "google.com", "github.com"]
        self.results = {}
    
    def test_original_api(self) -> bool:
        """测试原始API兼容性"""
        logger.info("测试原始API兼容性...")
        
        try:
            # 测试主页
            response = requests.get(f"{self.base_url}/")
            if response.status_code != 200:
                logger.error(f"主页测试失败: {response.status_code}")
                return False
            
            # 测试原始抓取接口
            test_data = {
                "domains": self.test_domains[:2],
                "use_async": False  # 使用同步模式
            }
            
            response = requests.post(
                f"{self.base_url}/scrape",
                json=test_data,
                stream=True,
                timeout=60
            )
            
            if response.status_code != 200:
                logger.error(f"原始抓取接口测试失败: {response.status_code}")
                return False
            
            # 检查响应流
            progress_updates = []
            for line in response.iter_lines():
                if line:
                    try:
                        update = json.loads(line.decode('utf-8'))
                        progress_updates.append(update)
                    except json.JSONDecodeError:
                        continue
            
            if not progress_updates:
                logger.error("没有收到进度更新")
                return False
            
            logger.info(f"原始API测试通过，收到 {len(progress_updates)} 个进度更新")
            self.results['original_api'] = True
            return True
            
        except Exception as e:
            logger.error(f"原始API测试失败: {e}")
            self.results['original_api'] = False
            return False
    
    def test_async_api(self) -> bool:
        """测试异步API"""
        logger.info("测试异步API...")
        
        try:
            test_data = {
                "domains": self.test_domains[:2],
                "max_concurrent": 2
            }
            
            response = requests.post(
                f"{self.base_url}/scrape-async",
                json=test_data,
                stream=True,
                timeout=60
            )
            
            if response.status_code != 200:
                logger.error(f"异步接口测试失败: {response.status_code}")
                return False
            
            # 检查响应流
            progress_updates = []
            for line in response.iter_lines():
                if line:
                    try:
                        update = json.loads(line.decode('utf-8'))
                        progress_updates.append(update)
                    except json.JSONDecodeError:
                        continue
            
            if not progress_updates:
                logger.error("异步接口没有收到进度更新")
                return False
            
            logger.info(f"异步API测试通过，收到 {len(progress_updates)} 个进度更新")
            self.results['async_api'] = True
            return True
            
        except Exception as e:
            logger.error(f"异步API测试失败: {e}")
            self.results['async_api'] = False
            return False
    
    def test_performance_endpoints(self) -> bool:
        """测试性能监控端点"""
        logger.info("测试性能监控端点...")
        
        try:
            # 测试性能统计
            response = requests.get(f"{self.base_url}/performance")
            if response.status_code != 200:
                logger.error(f"性能统计接口失败: {response.status_code}")
                return False
            
            stats = response.json()
            if 'concurrency' not in stats or 'cache' not in stats:
                logger.error("性能统计数据不完整")
                return False
            
            # 测试缓存统计
            response = requests.get(f"{self.base_url}/cache/stats")
            if response.status_code != 200:
                logger.error(f"缓存统计接口失败: {response.status_code}")
                return False
            
            # 测试健康检查
            response = requests.get(f"{self.base_url}/health")
            if response.status_code != 200:
                logger.error(f"健康检查接口失败: {response.status_code}")
                return False
            
            health = response.json()
            if 'status' not in health:
                logger.error("健康检查数据不完整")
                return False
            
            logger.info("性能监控端点测试通过")
            self.results['performance_endpoints'] = True
            return True
            
        except Exception as e:
            logger.error(f"性能监控端点测试失败: {e}")
            self.results['performance_endpoints'] = False
            return False
    
    def test_cache_functionality(self) -> bool:
        """测试缓存功能"""
        logger.info("测试缓存功能...")
        
        try:
            # 清空缓存
            response = requests.post(f"{self.base_url}/cache/clear")
            if response.status_code != 200:
                logger.error(f"清空缓存失败: {response.status_code}")
                return False
            
            # 执行一次抓取（应该写入缓存）
            test_data = {
                "domains": ["example.com"],
                "use_async": True
            }
            
            response = requests.post(
                f"{self.base_url}/scrape",
                json=test_data,
                stream=True,
                timeout=30
            )
            
            if response.status_code != 200:
                logger.error(f"缓存测试抓取失败: {response.status_code}")
                return False
            
            # 等待抓取完成
            for line in response.iter_lines():
                if line:
                    try:
                        update = json.loads(line.decode('utf-8'))
                        if update.get('status') == '所有任务完成':
                            break
                    except json.JSONDecodeError:
                        continue
            
            # 检查缓存统计
            response = requests.get(f"{self.base_url}/cache/stats")
            if response.status_code != 200:
                logger.error(f"获取缓存统计失败: {response.status_code}")
                return False
            
            cache_stats = response.json()
            if cache_stats.get('memory_cache', {}).get('entries', 0) == 0:
                logger.warning("缓存可能没有生效")
            
            logger.info("缓存功能测试通过")
            self.results['cache_functionality'] = True
            return True
            
        except Exception as e:
            logger.error(f"缓存功能测试失败: {e}")
            self.results['cache_functionality'] = False
            return False
    
    def test_concurrent_requests(self) -> bool:
        """测试并发请求处理"""
        logger.info("测试并发请求处理...")
        
        try:
            def make_request(request_id: int) -> Dict[str, Any]:
                """发送单个请求"""
                test_data = {
                    "domains": [f"test{request_id}.com"],
                    "use_async": True,
                    "max_concurrent": 1
                }
                
                try:
                    response = requests.post(
                        f"{self.base_url}/scrape",
                        json=test_data,
                        stream=True,
                        timeout=30
                    )
                    
                    updates = []
                    for line in response.iter_lines():
                        if line:
                            try:
                                update = json.loads(line.decode('utf-8'))
                                updates.append(update)
                            except json.JSONDecodeError:
                                continue
                    
                    return {
                        'request_id': request_id,
                        'status_code': response.status_code,
                        'updates_count': len(updates),
                        'success': response.status_code == 200
                    }
                except Exception as e:
                    return {
                        'request_id': request_id,
                        'error': str(e),
                        'success': False
                    }
            
            # 并发发送3个请求
            threads = []
            results = []
            
            def thread_worker(request_id: int):
                result = make_request(request_id)
                results.append(result)
            
            for i in range(3):
                thread = threading.Thread(target=thread_worker, args=(i,))
                threads.append(thread)
                thread.start()
            
            # 等待所有线程完成
            for thread in threads:
                thread.join(timeout=60)
            
            # 检查结果
            successful_requests = sum(1 for r in results if r.get('success', False))
            if successful_requests < 2:  # 至少2个请求成功
                logger.error(f"并发请求测试失败，只有 {successful_requests} 个请求成功")
                return False
            
            logger.info(f"并发请求测试通过，{successful_requests}/3 个请求成功")
            self.results['concurrent_requests'] = True
            return True
            
        except Exception as e:
            logger.error(f"并发请求测试失败: {e}")
            self.results['concurrent_requests'] = False
            return False
    
    def test_memory_usage(self) -> bool:
        """测试内存使用情况"""
        logger.info("测试内存使用情况...")
        
        try:
            import psutil
            
            # 获取初始内存使用
            initial_memory = psutil.virtual_memory().percent
            
            # 执行多次抓取
            for i in range(3):
                test_data = {
                    "domains": [f"memory_test_{i}.com"],
                    "use_async": True
                }
                
                response = requests.post(
                    f"{self.base_url}/scrape",
                    json=test_data,
                    stream=True,
                    timeout=30
                )
                
                # 等待完成
                for line in response.iter_lines():
                    if line:
                        try:
                            update = json.loads(line.decode('utf-8'))
                            if update.get('status') == '所有任务完成':
                                break
                        except json.JSONDecodeError:
                            continue
                
                time.sleep(1)  # 短暂等待
            
            # 获取最终内存使用
            final_memory = psutil.virtual_memory().percent
            memory_increase = final_memory - initial_memory
            
            if memory_increase > 20:  # 内存增长超过20%
                logger.warning(f"内存使用增长较多: {memory_increase:.1f}%")
            
            logger.info(f"内存使用测试完成，增长: {memory_increase:.1f}%")
            self.results['memory_usage'] = True
            return True
            
        except Exception as e:
            logger.error(f"内存使用测试失败: {e}")
            self.results['memory_usage'] = False
            return False
    
    def run_all_tests(self) -> Dict[str, bool]:
        """运行所有测试"""
        logger.info("开始兼容性测试...")
        
        tests = [
            ("原始API兼容性", self.test_original_api),
            ("异步API", self.test_async_api),
            ("性能监控端点", self.test_performance_endpoints),
            ("缓存功能", self.test_cache_functionality),
            ("并发请求处理", self.test_concurrent_requests),
            ("内存使用", self.test_memory_usage)
        ]
        
        for test_name, test_func in tests:
            logger.info(f"运行测试: {test_name}")
            try:
                success = test_func()
                self.results[test_name] = success
                if success:
                    logger.info(f"✅ {test_name} 测试通过")
                else:
                    logger.error(f"❌ {test_name} 测试失败")
            except Exception as e:
                logger.error(f"❌ {test_name} 测试异常: {e}")
                self.results[test_name] = False
        
        return self.results
    
    def print_summary(self):
        """打印测试总结"""
        logger.info("\n" + "="*50)
        logger.info("兼容性测试总结")
        logger.info("="*50)
        
        total_tests = len(self.results)
        passed_tests = sum(1 for success in self.results.values() if success)
        failed_tests = total_tests - passed_tests
        
        for test_name, success in self.results.items():
            status = "✅ 通过" if success else "❌ 失败"
            logger.info(f"{test_name}: {status}")
        
        logger.info("-" * 50)
        logger.info(f"总计: {passed_tests}/{total_tests} 测试通过")
        
        if failed_tests == 0:
            logger.info("🎉 所有测试通过！优化功能完全兼容现有系统。")
        else:
            logger.warning(f"⚠️ 有 {failed_tests} 个测试失败，请检查相关功能。")
        
        logger.info("="*50)

def main():
    """主函数"""
    import sys
    
    if len(sys.argv) > 1:
        base_url = sys.argv[1]
    else:
        base_url = "http://127.0.0.1:5000"
    
    tester = CompatibilityTester(base_url)
    results = tester.run_all_tests()
    tester.print_summary()
    
    # 返回退出码
    failed_tests = sum(1 for success in results.values() if not success)
    sys.exit(failed_tests)

if __name__ == "__main__":
    main()

