from django.urls import path
from . import views

urlpatterns = [
    # API endpoints
    path('api/login/', views.LoginView.as_view(), name='api_login'),
    path('api/tasks/', views.TaskListAPIView.as_view(), name='api_task_list'),
    path('api/tasks/<int:task_id>/', views.TaskUpdateAPIView.as_view(), name='api_task_update'),
    path('api/tasks/<int:task_id>/report/', views.TaskReportAPIView.as_view(), name='api_task_report'),
    
    # HTML admin panel views
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # Super admin views
    path('superadmin/dashboard/', views.superadmin_dashboard, name='superadmin_dashboard'),
    path('superadmin/manage-users/', views.superadmin_manage_users, name='superadmin_manage_users'),
    
    # Admin views
    path('admin/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin/create-task/', views.admin_create_task, name='admin_create_task'),
    path('admin/manage-tasks/', views.admin_manage_tasks, name='admin_manage_tasks'),
    path('admin/task/<int:task_id>/', views.task_detail, name='task_detail'),
    path('admin/task/<int:task_id>/report/', views.task_report, name='task_report'),
    
    # User views
    path('user/dashboard/', views.user_dashboard, name='user_dashboard'),
    path('user/my-tasks/', views.user_my_tasks, name='user_my_tasks'),
    path('user/task/<int:task_id>/', views.user_task_detail, name='user_task_detail'),
]
