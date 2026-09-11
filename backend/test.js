fetch('http://localhost:8000/api/trigger-alert', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    ward_name: 'Memnagar',
    risk_level: 'Extreme',
    message: 'Test alert'
  })
})
.then(res => res.json())
.then(data => console.log('Response from server:', data))
.catch(err => console.error('Error:', err));