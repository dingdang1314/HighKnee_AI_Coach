import mysql.connector
from mysql.connector import Error
from datetime import datetime
import threading
import os


class DatabaseManager:
    def __init__(self, host='localhost', user='root', password='121212aaa', database='highknee_coach'):
        """
        初始化数据库连接
        """
        self.connection = None
        self.host = host
        self.user = user
        self.password = password
        self.database = database
        self.connect()

    def connect(self):
        """连接MySQL数据库"""
        try:
            # 如果密码为空，尝试无密码连接
            if not self.password:
                self.connection = mysql.connector.connect(
                    host=self.host,
                    user=self.user,
                    database=self.database
                )
            else:
                self.connection = mysql.connector.connect(
                    host=self.host,
                    user=self.user,
                    password=self.password,
                    database=self.database
                )

            if self.connection.is_connected():
                print("成功连接到MySQL数据库")
                return True
        except Error as e:
            print(f"连接数据库时出错: {e}")
            self.connection = None
            return False

    def create_tables(self):
        """创建数据库表（如果不存在）"""
        if not self.connection:
            print("数据库连接失败，无法创建表")
            return False

        try:
            cursor = self.connection.cursor()

            #创建用户表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id VARCHAR(10) PRIMARY KEY,
                    name VARCHAR(50) NOT NULL UNIQUE,
                    avatar_path VARCHAR(255) DEFAULT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    login_count INT DEFAULT 0,
                    last_login DATETIME DEFAULT CURRENT_TIMESTAMP,
                    quote VARCHAR(500) DEFAULT NULL,
                    is_banned TINYINT DEFAULT 0
                )
            """)

            # 检查users表是否有quote字段，没有则添加
            cursor.execute("SHOW COLUMNS FROM users LIKE 'quote'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE users ADD COLUMN quote VARCHAR(500) DEFAULT NULL")
                print("已在users表中添加quote列")

            # 检查users表是否有is_banned字段，没有则添加
            cursor.execute("SHOW COLUMNS FROM users LIKE 'is_banned'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE users ADD COLUMN is_banned TINYINT DEFAULT 0")
                print("已在users表中添加is_banned列")

            # 创建视频表 - 如果不存在
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS videos (
                    id VARCHAR(100) PRIMARY KEY,
                    user_id VARCHAR(10),
                    filename VARCHAR(255) NOT NULL,
                    video_type ENUM('训练', '复盘') NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    duration FLOAT,
                    frame_count INT,
                    final_score FLOAT DEFAULT NULL,
                    summary_path VARCHAR(255),
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
                )
            """)

            # 创建帧得分表
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS frame_scores (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    video_id VARCHAR(20) NOT NULL,
                    frame_idx INT NOT NULL,
                    score INT NULL,
                    feedback VARCHAR(100),
                    thigh_angle FLOAT,
                    knee_angle FLOAT,
                    trunk_angle FLOAT,
                    cv_value FLOAT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (video_id) REFERENCES videos(id) ON DELETE CASCADE
                )
            """)

            # 【修改】检查videos表是否存在user_id列，如果不存在则添加
            cursor.execute("SHOW COLUMNS FROM videos LIKE 'user_id'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE videos ADD COLUMN user_id VARCHAR(10) DEFAULT NULL")
                print("已在videos表中添加user_id列")

            # 检查videos表是否存在final_score列，如果不存在则添加
            cursor.execute("SHOW COLUMNS FROM videos LIKE 'final_score'")
            if not cursor.fetchone():
                cursor.execute("ALTER TABLE videos ADD COLUMN final_score FLOAT DEFAULT NULL")
                print("已在videos表中添加final_score列")

            # 创建索引 - 确保在列添加之后再创建索引
            try:
                cursor.execute("CREATE INDEX idx_video_id ON frame_scores(video_id)")
                print("索引idx_video_id创建成功")
            except Error as e:
                if "Duplicate key name" in str(e):
                    print("索引idx_video_id已存在，跳过创建")
                else:
                    print(f"创建索引idx_video_id时出错: {e}")

            try:
                cursor.execute("CREATE INDEX idx_frame_idx ON frame_scores(frame_idx)")
                print("索引idx_frame_idx创建成功")
            except Error as e:
                if "Duplicate key name" in str(e):
                    print("索引idx_frame_idx已存在，跳过创建")
                else:
                    print(f"创建索引idx_frame_idx时出错: {e}")

            # 【修改】为videos表添加user_id索引（添加列后再创建索引）
            try:
                cursor.execute("CREATE INDEX idx_user_id ON videos(user_id)")
                print("索引idx_user_id创建成功")
            except Error as e:
                if "Duplicate key name" in str(e):
                    print("索引idx_user_id已存在，跳过创建")
                else:
                    print(f"创建索引idx_user_id时出错: {e}")

            # 【新增】修改 frame_scores 表的 score 字段，允许 NULL
            try:
                cursor.execute("ALTER TABLE frame_scores MODIFY COLUMN score INT NULL")
                print("frame_scores.score 字段已修改为允许 NULL")
            except Error as e:
                if "Duplicate column name" in str(e):
                    print("frame_scores.score 字段已允许 NULL，跳过修改")
                else:
                    print(f"修改 frame_scores.score 字段时出错: {e}")

            self.connection.commit()
            # 【新增】检查 frame_scores 表是否存在 is_action_peak 列
            try:
                cursor.execute("SHOW COLUMNS FROM frame_scores LIKE 'is_action_peak'")
                if not cursor.fetchone():
                    cursor.execute("ALTER TABLE frame_scores ADD COLUMN is_action_peak BOOLEAN DEFAULT FALSE")
                    print("已在 frame_scores 表中添加 is_action_peak 列")
            except Error as e:
                print(f"检查或添加 is_action_peak 列时出错: {e}")
            cursor.close()
            print("数据库表创建完成")
            return True
        except Error as e:
            print(f"创建表时出错: {e}")
            return False

    # ============ 用户相关方法 ============

    def get_next_user_id(self):
        """
        获取下一个用户ID（根据登录顺序分配，如001, 002...）
        跳过000（管理员专用ID）
        返回:
            新的用户ID字符串
        """
        if not self.connection:
            return "001"

        cursor = self.connection.cursor()
        cursor.execute("SELECT id FROM users WHERE id != '000' ORDER BY CAST(id AS UNSIGNED) DESC LIMIT 1")
        result = cursor.fetchone()
        cursor.close()
        
        if result:
            try:
                max_id = int(result[0])
                return f"{max_id + 1:03d}"
            except ValueError:
                return "001"
        return "001"

    def check_name_exists(self, name, exclude_user_id=None):
        """
        检查名字是否已被使用（包括普通用户和管理员）
        参数:
            name: 要检查的名字
            exclude_user_id: 排除的用户ID（用于修改名字时排除自己）

        返回:
            bool: 名字是否已存在
        """
        if not self.connection:
            return False

        cursor = self.connection.cursor()
        if exclude_user_id:
            cursor.execute("SELECT id FROM users WHERE name = %s AND id != %s", (name, exclude_user_id))
        else:
            cursor.execute("SELECT id FROM users WHERE name = %s", (name,))
        exists = cursor.fetchone() is not None
        cursor.close()
        return exists

    def create_user(self, name, is_admin=False):
        """
        创建新用户（无需注册，根据登录顺序分配账号）

        参数:
            name: 用户姓名
            is_admin: 是否为管理员

        返回:
            用户ID 或 None（如果失败）
        """
        if not self.connection:
            print("数据库连接失败，无法创建用户")
            return None

        cursor = self.connection.cursor()

        if is_admin:
            # 管理员登录：检查是否已有管理员账户（ID=000）
            cursor.execute("SELECT id, name FROM users WHERE id = '000'")
            existing_admin = cursor.fetchone()
            if existing_admin:
                # 管理员已存在，更新最后登录时间
                cursor.execute(
                    "UPDATE users SET last_login = NOW(), login_count = login_count + 1 WHERE id = '000'"
                )
                self.connection.commit()
                cursor.close()
                print(f"管理员已存在，登录ID: 000")
                return "000"
            else:
                # 创建新的管理员账户
                try:
                    cursor.execute(
                        "INSERT INTO users (id, name, login_count, last_login) VALUES ('000', %s, 1, NOW())",
                        (name,)
                    )
                    self.connection.commit()
                    cursor.close()
                    print(f"管理员创建成功: {name}, 登录ID: 000")
                    return "000"
                except Error as e:
                    print(f"创建管理员时出错: {e}")
                    cursor.close()
                    return None

        # 普通用户：检查用户名是否已存在（包括管理员）
        cursor.execute("SELECT id FROM users WHERE name = %s", (name,))
        existing = cursor.fetchone()
        if existing:
            # 用户已存在，更新最后登录时间
            cursor.execute(
                "UPDATE users SET last_login = NOW(), login_count = login_count + 1 WHERE name = %s",
                (name,)
            )
            self.connection.commit()
            user_id = existing[0]
            cursor.close()
            print(f"用户 {name} 已存在，登录ID: {user_id}")
            return user_id

        # 生成新用户ID
        user_id = self.get_next_user_id()

        try:
            cursor.execute(
                "INSERT INTO users (id, name, login_count, last_login) VALUES (%s, %s, 1, NOW())",
                (user_id, name)
            )
            self.connection.commit()
            cursor.close()
            print(f"新用户创建成功: {name}, 登录ID: {user_id}")
            return user_id
        except Error as e:
            print(f"创建用户时出错: {e}")
            cursor.close()
            return None

    def get_user(self, user_id):
        """
        获取用户信息

        参数:
            user_id: 用户ID

        返回:
            用户信息字典 或 None
        """
        if not self.connection:
            return None

        cursor = self.connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        user = cursor.fetchone()
        cursor.close()
        return user

    def update_user_avatar(self, user_id, avatar_path):
        """更新用户头像"""
        if not self.connection:
            return False

        try:
            cursor = self.connection.cursor()
            cursor.execute("UPDATE users SET avatar_path = %s WHERE id = %s", (avatar_path, user_id))
            self.connection.commit()
            cursor.close()
            return True
        except Error as e:
            print(f"更新头像时出错: {e}")
            return False

    def update_user_name(self, user_id, new_name):
        """更新用户名（检查所有用户包括管理员的名字冲突）"""
        if not self.connection:
            return False

        # 检查新用户名是否已被使用（包括管理员和其他所有用户）
        cursor = self.connection.cursor()
        cursor.execute("SELECT id FROM users WHERE name = %s AND id != %s", (new_name, user_id))
        if cursor.fetchone():
            cursor.close()
            return False  # 用户名已被占用

        try:
            cursor.execute("UPDATE users SET name = %s WHERE id = %s", (new_name, user_id))
            self.connection.commit()
            cursor.close()
            return True
        except Error as e:
            print(f"更新用户名时出错: {e}")
            return False

    def get_user_quote(self, user_id):
        """获取用户的名言"""
        if not self.connection:
            return None

        cursor = self.connection.cursor()
        cursor.execute("SELECT quote FROM users WHERE id = %s", (user_id,))
        result = cursor.fetchone()
        cursor.close()
        
        if result and result[0]:
            return result[0]
        return None

    def save_user_quote(self, user_id, quote):
        """保存用户的名言"""
        if not self.connection:
            return False

        try:
            cursor = self.connection.cursor()
            cursor.execute("UPDATE users SET quote = %s WHERE id = %s", (quote, user_id))
            self.connection.commit()
            cursor.close()
            return True
        except Error as e:
            print(f"保存名言时出错: {e}")
            return False

    def get_user_list(self, exclude_admin=True):
        """获取所有用户列表（默认排除管理员）"""
        if not self.connection:
            return []

        cursor = self.connection.cursor(dictionary=True)
        if exclude_admin:
            cursor.execute("SELECT * FROM users WHERE id != '000' ORDER BY login_count DESC")
        else:
            cursor.execute("SELECT * FROM users ORDER BY login_count DESC")
        users = cursor.fetchall()
        cursor.close()
        return users

    def get_all_users_with_stats(self):
        """获取所有用户及其训练统计（排除管理员）"""
        if not self.connection:
            return []

        cursor = self.connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE id != '000' ORDER BY id ASC")
        users = cursor.fetchall()
        
        result = []
        for user in users:
            uid = user['id']
            stats = self.get_user_training_stats(uid)
            user_with_stats = dict(user)
            user_with_stats['total_trainings'] = stats['total_trainings']
            user_with_stats['max_score'] = stats['max_score']
            user_with_stats['min_score'] = stats['min_score']
            user_with_stats['average_score'] = stats['average_score']
            result.append(user_with_stats)
        
        cursor.close()
        return result

    def ban_user(self, user_id):
        """封禁用户"""
        if not self.connection:
            return False

        try:
            cursor = self.connection.cursor()
            cursor.execute("UPDATE users SET is_banned = 1 WHERE id = %s", (user_id,))
            self.connection.commit()
            cursor.close()
            print(f"用户 {user_id} 已被封禁")
            return True
        except Error as e:
            print(f"封禁用户时出错: {e}")
            return False

    def unban_user(self, user_id):
        """解封用户"""
        if not self.connection:
            return False

        try:
            cursor = self.connection.cursor()
            cursor.execute("UPDATE users SET is_banned = 0 WHERE id = %s", (user_id,))
            self.connection.commit()
            cursor.close()
            print(f"用户 {user_id} 已解封")
            return True
        except Error as e:
            print(f"解封用户时出错: {e}")
            return False

    def is_user_banned(self, user_id):
        """检查用户是否被封禁"""
        if not self.connection:
            return False

        cursor = self.connection.cursor()
        cursor.execute("SELECT is_banned FROM users WHERE id = %s", (user_id,))
        result = cursor.fetchone()
        cursor.close()
        return result and result[0] == 1

    def get_admin_stats(self):
        """获取管理员统计信息"""
        if not self.connection:
            return {
                'total_users': 0,
                'total_trainings': 0,
                'max_training_count': 0,
                'highest_avg_score': 0,
                'lowest_avg_score': 0,
                'overall_avg_score': 0
            }

        try:
            cursor = self.connection.cursor(dictionary=True)

            # 用户总数（排除管理员）
            cursor.execute("SELECT COUNT(*) as cnt FROM users WHERE id != '000'")
            total_users = cursor.fetchone()['cnt']

            # 所有用户的总训练次数
            cursor.execute("""
                SELECT COUNT(*) as cnt FROM videos v
                JOIN users u ON v.user_id = u.id
                WHERE v.video_type = '训练' AND u.id != '000'
            """)
            total_trainings = cursor.fetchone()['cnt']

            # 每个用户的训练次数，取最大值
            cursor.execute("""
                SELECT u.id, COUNT(v.id) as training_count
                FROM users u
                LEFT JOIN videos v ON u.id = v.user_id AND v.video_type = '训练'
                WHERE u.id != '000'
                GROUP BY u.id
            """)
            user_training_counts = cursor.fetchall()
            max_training_count = max((r['training_count'] for r in user_training_counts), default=0)

            # 每个用户的平均得分
            cursor.execute("""
                SELECT u.id, AVG(v.final_score) as avg_score
                FROM users u
                LEFT JOIN videos v ON u.id = v.user_id AND v.video_type = '训练' AND v.final_score IS NOT NULL
                WHERE u.id != '000'
                GROUP BY u.id
            """)
            user_avg_scores = cursor.fetchall()
            
            valid_scores = [r['avg_score'] for r in user_avg_scores if r['avg_score'] is not None]
            highest_avg_score = round(max(valid_scores), 1) if valid_scores else 0
            lowest_avg_score = round(min(valid_scores), 1) if valid_scores else 0
            overall_avg_score = round(sum(valid_scores) / len(valid_scores), 1) if valid_scores else 0

            cursor.close()

            return {
                'total_users': total_users,
                'total_trainings': total_trainings,
                'max_training_count': max_training_count,
                'highest_avg_score': highest_avg_score,
                'lowest_avg_score': lowest_avg_score,
                'overall_avg_score': overall_avg_score
            }
        except Error as e:
            print(f"获取管理员统计时出错: {e}")
            return {
                'total_users': 0,
                'total_trainings': 0,
                'max_training_count': 0,
                'highest_avg_score': 0,
                'lowest_avg_score': 0,
                'overall_avg_score': 0
            }

    def delete_user(self, user_id):
        """
        删除用户及其所有相关数据

        参数:
            user_id: 用户ID

        返回:
            bool: 删除是否成功
        """
        if not self.connection:
            print("数据库连接失败，无法删除用户")
            return False

        try:
            cursor = self.connection.cursor()

            # 1. 获取用户的视频列表，删除相关文件
            cursor.execute("SELECT filename, summary_path FROM videos WHERE user_id = %s", (user_id,))
            videos = cursor.fetchall()
            for video in videos:
                filename = video[0]
                summary_path = video[1]
                # 删除视频文件
                if filename and os.path.exists(filename):
                    try:
                        os.remove(filename)
                        print(f"已删除视频文件: {filename}")
                    except Exception as e:
                        print(f"删除视频文件失败: {filename}, 错误: {e}")
                # 删除复盘文件
                if summary_path and os.path.exists(summary_path):
                    try:
                        os.remove(summary_path)
                        print(f"已删除复盘文件: {summary_path}")
                    except Exception as e:
                        print(f"删除复盘文件失败: {summary_path}, 错误: {e}")

            # 2. 删除帧得分记录（通过视频ID关联）
            cursor.execute("""
                DELETE fs FROM frame_scores fs
                INNER JOIN videos v ON fs.video_id = v.id
                WHERE v.user_id = %s
            """, (user_id,))

            # 3. 删除视频记录
            cursor.execute("DELETE FROM videos WHERE user_id = %s", (user_id,))
            print(f"已删除用户 {user_id} 的视频记录")

            # 4. 获取用户头像路径
            cursor.execute("SELECT avatar_path FROM users WHERE id = %s", (user_id,))
            result = cursor.fetchone()
            avatar_path = result[0] if result else None

            # 5. 删除用户记录
            cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
            self.connection.commit()
            cursor.close()

            # 6. 删除头像文件
            if avatar_path and os.path.exists(avatar_path):
                try:
                    os.remove(avatar_path)
                    print(f"已删除头像文件: {avatar_path}")
                except Exception as e:
                    print(f"删除头像文件失败: {avatar_path}, 错误: {e}")

            print(f"用户 {user_id} 已完全删除")
            return True

        except Error as e:
            print(f"删除用户时出错: {e}")
            self.connection.rollback()
            return False

    # ============ 视频相关方法 ============

    def generate_video_id(self, video_type='训练', user_id=None):
        """
        生成视频ID：0405001格式（日期+序号）

        参数:
            video_type: 视频类型（'训练'或'复盘'）
            user_id: 用户ID

        返回:
            视频ID字符串
        """
        # 如果数据库连接失败，使用备用ID生成方法
        if not self.connection:
            today = datetime.now()
            date_str = today.strftime("%m%d")
            import time
            millisecond = int(time.time() * 1000) % 1000
            return f"{date_str}{millisecond:03d}"

        today = datetime.now()
        date_str = today.strftime("%m%d")  # 0405

        cursor = self.connection.cursor()
        # 查询当天同类型视频的最大序号（针对特定用户）
        query = """
            SELECT id FROM videos
            WHERE DATE(created_at) = CURDATE()
            AND video_type = %s
            AND (user_id = %s OR user_id IS NULL)
            ORDER BY id DESC LIMIT 1
        """
        cursor.execute(query, (video_type, user_id))
        result = cursor.fetchone()

        if result:
            last_id = result[0]
            try:
                last_num = int(last_id[4:])  # 提取序号部分
                new_num = last_num + 1
            except ValueError:
                new_num = 1
        else:
            new_num = 1

        cursor.close()
        return f"{date_str}{new_num:03d}"

    def insert_video(self, video_id, filename, video_type, duration=None, frame_count=None, user_id=None, final_score=None, summary_path=None):
        """
        插入视频记录

        参数:
            video_id: 视频ID
            filename: 文件名
            video_type: 视频类型
            duration: 视频时长（秒）
            frame_count: 帧数
            user_id: 用户ID
            final_score: 最终得分
            summary_path: 复盘视频路径（可选）
        """
        if not self.connection:
            print("数据库连接失败，无法插入视频记录")
            return

        cursor = self.connection.cursor()
        query = """
            INSERT INTO videos (id, user_id, filename, video_type, duration, frame_count, final_score, summary_path)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """
        cursor.execute(query, (video_id, user_id, filename, video_type, duration, frame_count, final_score, summary_path))
        self.connection.commit()
        cursor.close()

    def get_user_videos(self, user_id, video_type=None):
        """
        获取用户的所有视频记录

        参数:
            user_id: 用户ID
            video_type: 视频类型筛选（可选）

        返回:
            视频记录列表
        """
        if not self.connection:
            return []

        cursor = self.connection.cursor(dictionary=True)
        if video_type:
            query = """
                SELECT * FROM videos
                WHERE user_id = %s AND video_type = %s
                ORDER BY created_at DESC
            """
            cursor.execute(query, (user_id, video_type))
        else:
            query = """
                SELECT * FROM videos
                WHERE user_id = %s
                ORDER BY created_at DESC
            """
            cursor.execute(query, (user_id,))

        videos = cursor.fetchall()
        cursor.close()
        return videos

    def get_training_videos(self, user_id):
        """获取用户的训练视频（不含复盘）"""
        if not self.connection:
            return []

        cursor = self.connection.cursor(dictionary=True)
        query = """
            SELECT * FROM videos
            WHERE user_id = %s AND video_type = '训练'
            ORDER BY created_at DESC
        """
        cursor.execute(query, (user_id,))
        videos = cursor.fetchall()
        cursor.close()
        return videos

    def get_review_videos(self, user_id):
        """获取用户的复盘视频"""
        if not self.connection:
            return []

        cursor = self.connection.cursor(dictionary=True)
        query = """
            SELECT * FROM videos
            WHERE user_id = %s AND video_type = '复盘'
            ORDER BY created_at DESC
        """
        cursor.execute(query, (user_id,))
        videos = cursor.fetchall()
        cursor.close()
        return videos

    def get_video(self, video_id):
        """获取单个视频信息"""
        if not self.connection:
            return None

        cursor = self.connection.cursor(dictionary=True)
        cursor.execute("SELECT * FROM videos WHERE id = %s", (video_id,))
        video = cursor.fetchone()
        cursor.close()
        return video

    def get_frame_scores(self, video_id):
        """
        获取视频的帧得分

        参数:
            video_id: 视频ID

        返回:
            帧记录字典 {帧号: {得分, 反馈, 角度等}}
        """
        if not self.connection:
            print("数据库连接失败，无法获取帧得分")
            return {}

        cursor = self.connection.cursor(dictionary=True)
        query = """
                    SELECT frame_idx, score, feedback, thigh_angle, knee_angle, trunk_angle, cv_value, is_action_peak
                    FROM frame_scores
                    WHERE video_id = %s
                    ORDER BY frame_idx
                """
        cursor.execute(query, (video_id,))
        results = cursor.fetchall()
        cursor.close()

        # 转换为字典格式
        frame_dict = {}
        for row in results:
            frame_dict[row['frame_idx']] = {
                'score': row['score'],
                'feedback': row['feedback'],
                'thigh_angle': row['thigh_angle'],
                'knee_angle': row['knee_angle'],
                'trunk_angle': row['trunk_angle'],
                'cv_value': row['cv_value'],
                'is_action_peak': row.get('is_action_peak', False)  # 提取动作最高点标签
            }
        return frame_dict

    def get_video_average_score(self, video_id):
        """计算单个视频的平均得分（仅统计有效得分）"""
        if not self.connection:
            return None

        cursor = self.connection.cursor()
        # 只统计得分>0的有效帧
        query = """
            SELECT AVG(score) FROM frame_scores
            WHERE video_id = %s AND score > 0
        """
        cursor.execute(query, (video_id,))
        result = cursor.fetchone()[0]
        cursor.close()
        return result if result else None

    def update_video_summary_path(self, video_id, summary_path):
        """更新复盘视频路径"""
        if not self.connection:
            print("数据库连接失败，无法更新复盘视频路径")
            return

        cursor = self.connection.cursor()
        query = "UPDATE videos SET summary_path = %s WHERE id = %s"
        cursor.execute(query, (summary_path, video_id))
        self.connection.commit()
        cursor.close()

    def update_video_final_score(self, video_id, final_score):
        """更新视频的最终得分"""
        if not self.connection:
            print("数据库连接失败，无法更新最终得分")
            return

        cursor = self.connection.cursor()
        query = "UPDATE videos SET final_score = %s WHERE id = %s"
        cursor.execute(query, (final_score, video_id))
        self.connection.commit()
        cursor.close()

    # ============ 统计相关方法 ============

    def get_user_training_stats(self, user_id):
        """
        获取用户的训练统计信息

        返回:
            包含训练次数、平均分等统计信息的字典
            total_trainings: 训练视频数量（每个训练视频=1次训练）
            average_score: 有得分记录的训练的平均分
            scores: 有得分的训练记录列表
        """
        if not self.connection:
            return {'total_trainings': 0, 'average_score': 0, 'scores': []}

        cursor = self.connection.cursor(dictionary=True)

        # 获取所有训练视频（统计训练次数）
        all_videos_query = """
            SELECT COUNT(*) as total_count
            FROM videos
            WHERE user_id = %s AND video_type = '训练'
        """
        cursor.execute(all_videos_query, (user_id,))
        total_count_result = cursor.fetchone()
        total_trainings = total_count_result['total_count'] if total_count_result else 0

        # 获取有得分的训练视频（用于计算平均分）
        query = """
            SELECT final_score, created_at, duration
            FROM videos
            WHERE user_id = %s AND video_type = '训练' AND final_score IS NOT NULL
            ORDER BY created_at ASC
        """
        cursor.execute(query, (user_id,))
        videos = cursor.fetchall()
        cursor.close()

        scores = []
        for video in videos:
            if video['final_score'] is not None:
                scores.append({
                    'score': video['final_score'],
                    'date': video['created_at'],
                    'duration': video['duration']
                })

        total_with_scores = len(scores)
        avg = sum(s['score'] for s in scores) / total_with_scores if total_with_scores > 0 else 0
        
        # 计算最高得分和最低得分
        max_score = max(s['score'] for s in scores) if scores else 0
        min_score = min(s['score'] for s in scores) if scores else 0

        return {
            'total_trainings': total_trainings,  # 所有训练视频数量
            'average_score': round(avg, 1),
            'max_score': round(max_score, 1),
            'min_score': round(min_score, 1),
            'scores': scores  # 有得分的训练记录
        }

    def delete_video(self, video_id):
        """
        删除视频记录及相关数据（帧得分、视频文件）

        参数:
            video_id: 视频ID

        返回:
            bool: 删除是否成功
        """
        if not self.connection:
            print("数据库连接失败，无法删除视频")
            return False

        try:
            cursor = self.connection.cursor()

            # 获取视频信息，包括关联的复盘视频
            cursor.execute("SELECT filename, summary_path, user_id FROM videos WHERE id = %s", (video_id,))
            video = cursor.fetchone()
            
            if not video:
                print(f"视频 {video_id} 不存在")
                cursor.close()
                return False
                
            filename, summary_path, user_id = video
            print(f"[DELETE] 开始删除视频: id={video_id}, filename={filename}, summary_path={summary_path}")

            # 删除帧得分记录
            cursor.execute("DELETE FROM frame_scores WHERE video_id = %s", (video_id,))
            print(f"已删除视频 {video_id} 的帧得分记录")

            # 删除视频文件 - 尝试多种可能的路径
            if filename:
                # 获取可能的目录列表
                possible_dirs = [
                    os.path.join(os.getcwd(), "recordings"),
                    os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings"),
                    "recordings",
                    os.getcwd()
                ]
                
                deleted = False
                for base_dir in possible_dirs:
                    video_path = os.path.join(base_dir, filename) if not os.path.isabs(filename) else filename
                    if os.path.exists(video_path):
                        try:
                            os.remove(video_path)
                            print(f"已删除视频文件: {video_path}")
                            deleted = True
                            break
                        except Exception as e:
                            print(f"删除视频文件失败: {video_path}, 错误: {e}")
                
                if not deleted:
                    print(f"警告: 无法找到并删除视频文件 {filename}")

            #如果存在复盘视频，也删除复盘视频文件
            if summary_path:
                if os.path.exists(summary_path):
                    try:
                        os.remove(summary_path)
                        print(f"已删除复盘视频文件: {summary_path}")
                    except Exception as e:
                        print(f"删除复盘视频文件失败: {summary_path}, 错误: {e}")
                else:
                    # 尝试其他可能的路径
                    base_name = os.path.basename(summary_path)
                    for base_dir in possible_dirs:
                        alt_path = os.path.join(base_dir, base_name)
                        if os.path.exists(alt_path):
                            try:
                                os.remove(alt_path)
                                print(f"已删除复盘视频文件(备用): {alt_path}")
                                break
                            except Exception as e:
                                print(f"删除复盘视频文件失败: {alt_path}, 错误: {e}")

            # 检查并删除关联的复盘视频记录
            # 复盘视频ID格式为 "{video_id}_复盘"
            review_video_id = f"{video_id}_复盘"
            cursor.execute("SELECT filename, summary_path FROM videos WHERE id = %s", (review_video_id,))
            review_video = cursor.fetchone()
            if review_video:
                review_filename, review_summary_path = review_video
                # 删除复盘视频的帧得分
                cursor.execute("DELETE FROM frame_scores WHERE video_id = %s", (review_video_id,))
                # 删除复盘视频文件
                if review_filename:
                    deleted = False
                    for base_dir in possible_dirs:
                        review_path = os.path.join(base_dir, review_filename) if not os.path.isabs(review_filename) else review_filename
                        if os.path.exists(review_path):
                            try:
                                os.remove(review_path)
                                print(f"已删除复盘视频文件: {review_path}")
                                deleted = True
                                break
                            except Exception as e:
                                print(f"删除复盘视频文件失败: {review_path}, 错误: {e}")
                    if not deleted:
                        print(f"警告: 无法找到并删除复盘视频文件 {review_filename}")
                # 删除复盘视频记录
                cursor.execute("DELETE FROM videos WHERE id = %s", (review_video_id,))
                print(f"已删除关联的复盘视频记录: {review_video_id}")

            # 删除视频记录
            cursor.execute("DELETE FROM videos WHERE id = %s", (video_id,))
            self.connection.commit()
            cursor.close()

            print(f"视频 {video_id} 已完全删除")
            return True

        except Error as e:
            print(f"删除视频时出错: {e}")
            self.connection.rollback()
            return False

    def get_realtime_scores_for_chart(self, video_id):
        """
        获取视频的所有实时得分，用于绘制实时得分曲线图
        包含所有帧（包括未检测到人的帧）

        参数:
            video_id: 视频ID

        返回:
            [(frame_idx, score), ...] - score 可能为 None 表示该帧未检测到人
        """
        if not self.connection:
            return []

        cursor = self.connection.cursor()
        query = """
            SELECT frame_idx, score FROM frame_scores
            WHERE video_id = %s
            ORDER BY frame_idx
        """
        cursor.execute(query, (video_id,))
        results = cursor.fetchall()
        cursor.close()
        return results

    def close(self):
        """关闭数据库连接"""
        if self.connection and self.connection.is_connected():
            self.connection.close()
            print("数据库连接已关闭")
