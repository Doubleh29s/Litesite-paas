import React, { useEffect, useState, useRef } from 'react';
import { 
  Container, Typography, Box, Paper, Button, Chip, LinearProgress, 
  Link, Card, CardContent, CardActions 
} from '@mui/material';
import { 
  CloudUpload as CloudUploadIcon, 
  Delete as DeleteIcon, 
  Launch as LaunchIcon,
  RocketLaunch as RocketLaunchIcon,
  ErrorOutline as ErrorOutlineIcon
} from '@mui/icons-material';
import api from '../api';
import { useAuth } from '../authContext';

interface Deployment {
  deploy_id: string;
  name: string;
  status: 'pending' | 'building' | 'success' | 'failed';
  created_at: string;
  app_url?: string; // 手动构造
}

const Dashboard: React.FC = () => {
  const { user, logout } = useAuth();
  const [deployment, setDeployment] = useState<Deployment | null>(null);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  
  // 轮询定时器引用
  const pollTimer = useRef<number | null>(null);

  const fetchDeployments = async () => {
    try {
      const res = await api.get('/deploy/list');
      if (res.data && res.data.length > 0) {
        setDeployment(res.data[0]);
      } else {
        setDeployment(null);
      }
    } catch (err) {
      console.error("Fetch deployments failed", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDeployments();
    return () => stopPolling();
  }, []);

  // 轮询逻辑
  useEffect(() => {
    if (deployment && deployment.status === 'building') {
      startPolling();
    } else {
      stopPolling();
    }
  }, [deployment?.status]);

  const startPolling = () => {
    if (pollTimer.current) return;
    pollTimer.current = window.setInterval(async () => {
      const res = await api.get('/deploy/list');
      if (res.data && res.data.length > 0) {
        const newData = res.data[0];
        if (newData.status !== 'building') {
          setDeployment(newData); // 状态更新了，effect 会触发停止轮询
        }
      }
    }, 5000);
  };

  const stopPolling = () => {
    if (pollTimer.current) {
      clearInterval(pollTimer.current);
      pollTimer.current = null;
    }
  };

  const handleUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    if (!event.target.files || event.target.files.length === 0) return;
    
    const file = event.target.files[0];
    if (!file.name.endsWith('.zip')) {
      alert("请上传 .zip 文件");
      return;
    }

    setUploading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const res = await api.post('/deploy/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      // 上传成功，设置本地状态
      setDeployment({
        deploy_id: res.data.deploy_id,
        name: file.name,
        status: res.data.status,
        created_at: new Date().toISOString(),
        app_url: res.data.app_url
      });
    } catch (err: any) {
      alert(err.response?.data?.detail || "上传失败");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async () => {
    if (!deployment) return;
    if (!confirm("确定要删除当前部署吗？这将清除所有数据。")) return;

    try {
      await api.delete(`/deploy/${deployment.deploy_id}`);
      setDeployment(null);
    } catch (err) {
      console.error("Delete failed", err);
      alert("删除失败");
    }
  };

  const getAppUrl = (id: string) => {
    const protocol = import.meta.env.VITE_PROTOCOL;
    const prefix = import.meta.env.VITE_DOMAIN_PREFIX;
    const suffix = import.meta.env.VITE_DOMAIN_SUFFIX;
    return `${protocol}://${prefix}-${id}.${suffix}`;
  };

  // 定义共用的玻璃拟态样式
  const glassStyle = {
    background: 'rgba(255, 255, 255, 0.05)',
    backdropFilter: 'blur(20px)',
    WebkitBackdropFilter: 'blur(20px)',
    borderRadius: 4,
    border: '1px solid rgba(255, 255, 255, 0.1)',
    boxShadow: '0 8px 32px 0 rgba(0, 0, 0, 0.37)',
    color: '#fff',
  };

  if (loading) return <LinearProgress sx={{ bgcolor: '#333', '& .MuiLinearProgress-bar': { bgcolor: '#90caf9' } }} />;

  return (
    <Box sx={{ 
      background: 'linear-gradient(135deg, #121212 0%, #3a3a3a 100%)', 
      minHeight: '100vh', 
      py: 6 
    }}>
      <Container maxWidth="md">
        <Box display="flex" justifyContent="space-between" alignItems="center" mb={4}>
          <Typography variant="h5" sx={{ fontWeight: 'bold', color: '#fff' }}>欢迎, {user?.username}</Typography>
          <Button 
            variant="outlined" 
            onClick={logout}
            sx={{ 
              color: '#fff', 
              borderColor: 'rgba(255,255,255,0.5)',
              '&:hover': { borderColor: '#fff', bgcolor: 'rgba(255,255,255,0.1)' }
            }}
          >
            退出登录
          </Button>
        </Box>

        {!deployment ? (
        <Paper 
          sx={{ 
            ...glassStyle,
            p: 6, 
            textAlign: 'center', 
            borderStyle: 'dashed', 
            borderWidth: 2, 
            borderColor: 'rgba(255, 255, 255, 0.3)',
          }}
        >
          <CloudUploadIcon sx={{ fontSize: 60, color: 'rgba(255,255,255,0.7)', mb: 2 }} />
          <Typography variant="h6" gutterBottom sx={{ color: '#fff' }}>
            还没有部署应用
          </Typography>
          <Typography variant="body2" sx={{ color: 'rgba(255,255,255,0.6)', mb: 3 }}>
            上传您的 Python/Nodejs/Go 代码包 (.zip)，我们将为您自动构建并部署。
            <br />
            请确保根目录下有 Dockerfile 或 requirements.txt。
          </Typography>
          
          <Button
            variant="contained"
            component="label"
            disabled={uploading}
            size="large"
            sx={{ 
              bgcolor: '#fff', 
              color: '#000', 
              fontWeight: 'bold',
              '&:hover': { bgcolor: 'rgba(255,255,255,0.8)' }
            }}
          >
            {uploading ? "上传中..." : "选择 .zip 文件上传"}
            <input
              type="file"
              hidden
              accept=".zip"
              onChange={handleUpload}
            />
          </Button>
        </Paper>
      ) : (
        <Card sx={glassStyle} elevation={0}>
          <CardContent>
            <Box display="flex" justifyContent="space-between" alignItems="flex-start">
              <div>
                <Typography variant="h5" gutterBottom component="div" sx={{ color: '#fff' }}>
                  {deployment.name}
                </Typography>
                <Typography variant="body2" gutterBottom sx={{ color: 'rgba(255,255,255,0.6)' }}>
                  ID: {deployment.deploy_id}
                </Typography>
                <Typography variant="body2" sx={{ color: 'rgba(255,255,255,0.6)' }}>
                  创建时间: {new Date(deployment.created_at).toLocaleString()}
                </Typography>
              </div>
              <StatusChip status={deployment.status} />
            </Box>

            <Box mt={4}>
              <Typography variant="subtitle1" gutterBottom sx={{ color: '#fff' }}>应用状态</Typography>
              {deployment.status === 'building' && (
                <Box sx={{ width: '100%', mt: 1 }}>
                  <LinearProgress sx={{ bgcolor: 'rgba(255,255,255,0.1)', '& .MuiLinearProgress-bar': { bgcolor: '#90caf9' } }} />
                  <Typography variant="caption" sx={{ mt: 1, display: 'block', color: 'rgba(255,255,255,0.6)' }}>
                    正在构建镜像并部署到集群... (这可能需要几分钟)
                  </Typography>
                </Box>
              )}
              
              {deployment.status === 'success' && (
                <Box mt={2} p={3} borderRadius={2} sx={{ bgcolor: 'rgba(76, 175, 80, 0.1)', border: '1px solid rgba(76, 175, 80, 0.3)' }}>
                  <Box display="flex" alignItems="center" mb={1}>
                    <RocketLaunchIcon sx={{ color: '#66bb6a', mr: 1, fontSize: 28 }} />
                    <Typography variant="h6" sx={{ color: '#66bb6a', fontWeight: 'bold' }}>
                      部署成功
                    </Typography>
                  </Box>
                  <Link 
                    href={getAppUrl(deployment.deploy_id)} 
                    target="_blank" 
                    rel="noopener"
                    underline="none"
                    sx={{ 
                      display: 'flex', 
                      alignItems: 'center', 
                      justifyContent: 'space-between',
                      fontWeight: 'bold', 
                      fontSize: '1rem', 
                      color: '#fff',
                      bgcolor: 'rgba(255,255,255,0.1)',
                      p: 2,
                      borderRadius: 1,
                      border: '1px solid rgba(255,255,255,0.1)',
                      transition: 'all 0.2s',
                      '&:hover': {
                         bgcolor: 'rgba(255,255,255,0.2)',
                         borderColor: 'rgba(255,255,255,0.3)'
                      }
                    }}
                  >
                    {getAppUrl(deployment.deploy_id)} 
                    <LaunchIcon sx={{ fontSize: 20, color: '#90caf9' }} />
                  </Link>
                </Box>
              )}

              {deployment.status === 'failed' && (
                <Box mt={2} p={2} borderRadius={1} display="flex" alignItems="flex-start" sx={{ bgcolor: 'rgba(244, 67, 54, 0.15)', border: '1px solid rgba(244, 67, 54, 0.5)' }}>
                  <ErrorOutlineIcon sx={{ color: '#ef5350', mr: 1.5, mt: 0.3 }} />
                  <Typography sx={{ color: '#e57373' }}>
                    构建失败。请检查您的代码包（Dockerfile 配置是否正确）。您可以删除后重新尝试。
                  </Typography>
                </Box>
              )}
            </Box>
          </CardContent>
          <CardActions sx={{ justifyContent: 'flex-end', p: 2 }}>
            <Button 
              variant="contained"
              startIcon={<DeleteIcon />} 
              color="error" 
              onClick={handleDelete}
              sx={{ borderRadius: 8, px: 3, fontWeight: 'bold', textTransform: 'none' }}
            >
              删除部署
            </Button>
          </CardActions>
        </Card>
      )}
      </Container>
    </Box>
  );
};

const StatusChip = ({ status }: { status: string }) => {
  let color: "default" | "primary" | "secondary" | "error" | "info" | "success" | "warning" = "default";
  let label = status;

  switch (status) {
    case 'success':
      color = "success";
      label = "运行中";
      break;
    case 'building':
      color = "warning";
      label = "构建中";
      break;
    case 'failed':
      color = "error";
      label = "失败";
      break;
    case 'pending':
      color = "default";
      label = "等待中";
      break;
  }

  return <Chip label={label} color={color} variant="filled" />;
};

export default Dashboard;