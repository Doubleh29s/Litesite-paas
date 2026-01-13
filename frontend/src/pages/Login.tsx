import React, { useState } from 'react';
import { 
  Container, Box, Typography, TextField, Button, Paper, Tabs, Tab, Alert 
} from '@mui/material';
import { useNavigate } from 'react-router-dom';
import api from '../api';
import { useAuth } from '../authContext';

const Login: React.FC = () => {
  const [tabValue, setTabValue] = useState(0); // 0 for Login, 1 for Register
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const navigate = useNavigate();
  const { login } = useAuth();

  const handleTabChange = (_: React.SyntheticEvent, newValue: number) => {
    setTabValue(newValue);
    setErrorMsg('');
    setSuccessMsg('');
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');
    try {
      const formData = new FormData();
      formData.append('username', username);
      formData.append('password', password);
      
      const response = await api.post('/login', formData, {
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
      });
      
      login(response.data.access_token);
      navigate('/'); // 跳转到仪表盘
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || '登录失败，请检查用户名和密码');
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');
    try {
      await api.post('/register', {
        username,
        password,
        invite_code: inviteCode
      });
      setSuccessMsg('注册成功！请切换到登录页进行登录。');
      setTabValue(0); // 自动切回登录
      setPassword(''); // 清空密码
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || '注册失败');
    }
  };

  return (
    <Box 
      sx={{ 
        minHeight: '100vh', 
        display: 'flex', 
        alignItems: 'center', 
        justifyContent: 'center',
        // 回归纯净的黑灰线性渐变 (去除了蓝色调)
        background: 'linear-gradient(135deg, #121212 0%, #3a3a3a 100%)',
        position: 'relative',
        overflow: 'hidden'
      }}
    >
      <Container maxWidth="xs" sx={{ position: 'relative', zIndex: 1 }}>
        <Paper 
          elevation={24} 
          sx={{ 
            p: 4, 
            background: 'rgba(255, 255, 255, 0.08)', 
            backdropFilter: 'blur(20px)',
            WebkitBackdropFilter: 'blur(20px)', // 兼容 Safari
            borderRadius: 4,
            border: '1px solid rgba(255, 255, 255, 0.2)',
            boxShadow: '0 8px 32px 0 rgba(0, 0, 0, 0.37)',
          }}
        >
          <Typography 
            variant="h4" 
            align="center" 
            gutterBottom 
            sx={{ 
              fontWeight: 'bold', 
              color: '#fff',
              letterSpacing: 2,
              mb: 3
            }}
          >
            LiteSite
          </Typography>
          
          <Tabs 
            value={tabValue} 
            onChange={handleTabChange} 
            variant="fullWidth" 
            sx={{ 
              mb: 3,
              '& .MuiTab-root': { color: 'rgba(255, 255, 255, 0.6)' },
              '& .Mui-selected': { color: '#fff !important' },
              '& .MuiTabs-indicator': { backgroundColor: '#fff' }
            }}
          >
            <Tab label="登录" />
            <Tab label="注册" />
          </Tabs>

          {errorMsg && <Alert severity="error" variant="filled" sx={{ mb: 2, bgcolor: 'rgba(211, 47, 47, 0.8)' }}>{errorMsg}</Alert>}
          {successMsg && <Alert severity="success" variant="filled" sx={{ mb: 2, bgcolor: 'rgba(46, 125, 50, 0.8)' }}>{successMsg}</Alert>}

          {tabValue === 0 && (
            <form onSubmit={handleLogin}>
              <TextField
                fullWidth label="用户名" margin="normal"
                value={username} onChange={(e) => setUsername(e.target.value)}
                required
                variant="outlined"
                sx={inputStyles}
              />
              <TextField
                fullWidth label="密码" type="password" margin="normal"
                value={password} onChange={(e) => setPassword(e.target.value)}
                required
                variant="outlined"
                sx={inputStyles}
              />
              <Button 
                type="submit" 
                fullWidth 
                variant="contained" 
                size="large" 
                sx={{ 
                  mt: 3, 
                  py: 1.5, 
                  bgcolor: '#fff', 
                  color: '#000',
                  '&:hover': { bgcolor: 'rgba(255,255,255,0.8)' },
                  fontWeight: 'bold'
                }}
              >
                登录
              </Button>
            </form>
          )}

          {tabValue === 1 && (
            <form onSubmit={handleRegister}>
              <TextField
                fullWidth label="用户名" margin="normal"
                value={username} onChange={(e) => setUsername(e.target.value)}
                required
                sx={inputStyles}
              />
              <TextField
                fullWidth label="密码" type="password" margin="normal"
                value={password} onChange={(e) => setPassword(e.target.value)}
                required
                sx={inputStyles}
              />
              <TextField
                fullWidth label="邀请码" margin="normal"
                value={inviteCode} onChange={(e) => setInviteCode(e.target.value)}
                required
                helperText="请输入管理员提供的邀请码"
                sx={{
                  ...inputStyles,
                  '& .MuiFormHelperText-root': { color: 'rgba(255,255,255,0.5)' }
                }}
              />
              <Button 
                type="submit" 
                fullWidth 
                variant="contained" 
                size="large" 
                sx={{ 
                  mt: 3, 
                  py: 1.5, 
                  bgcolor: '#fff', 
                  color: '#000',
                  '&:hover': { bgcolor: 'rgba(255,255,255,0.8)' },
                  fontWeight: 'bold'
                }}
              >
                注册账户
              </Button>
            </form>
          )}
        </Paper>
      </Container>
    </Box>
  );
};

// 提取共用的输入框样式
const inputStyles = {
  '& .MuiOutlinedInput-root': {
    color: '#fff',
    '& fieldset': { borderColor: 'rgba(255, 255, 255, 0.2)' },
    '&:hover fieldset': { borderColor: 'rgba(255, 255, 255, 0.4)' },
    '&.Mui-focused fieldset': { borderColor: '#fff' },
  },
  '& .MuiInputLabel-root': { color: 'rgba(255, 255, 255, 0.6)' },
  '& .MuiInputLabel-root.Mui-focused': { color: '#fff' },
};

export default Login;
