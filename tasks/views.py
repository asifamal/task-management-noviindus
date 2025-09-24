from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from django.db.models import Q
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.authentication import JWTAuthentication
from .models import Task, Profile
import json
from datetime import datetime


class LoginView(APIView):
    permission_classes = []
    authentication_classes = []
    
    def post(self, request):
        try:
            data = json.loads(request.body)
            username = data.get('username')
            password = data.get('password')
            
            if not username or not password:
                return Response(
                    {'error': 'Username and password are required'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            user = authenticate(username=username, password=password)
            if user is None:
                return Response(
                    {'error': 'Invalid credentials'}, 
                    status=status.HTTP_401_UNAUTHORIZED
                )
            
            refresh = RefreshToken.for_user(user)
            return Response({
                'access': str(refresh.access_token),
                'refresh': str(refresh),
            }, status=status.HTTP_200_OK)
            
        except json.JSONDecodeError:
            return Response(
                {'error': 'Invalid JSON'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class TaskListAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        try:
            user = request.user
            profile = user.profile
            
            if profile.is_superadmin():
                tasks = Task.objects.all().order_by('-created_at')
            elif profile.is_admin():
                managed_user_ids = Profile.objects.filter(managed_by=user).values_list('user_id', flat=True)
                tasks = Task.objects.filter(
                    Q(assigned_to=user) | Q(assigned_to_id__in=managed_user_ids)
                ).order_by('-created_at')
            else:
                tasks = Task.objects.filter(assigned_to=user).order_by('-created_at')
            
            tasks_data = []
            for task in tasks:
                tasks_data.append({
                    'id': task.id,
                    'title': task.title,
                    'description': task.description,
                    'assigned_to': {
                        'id': task.assigned_to.id,
                        'username': task.assigned_to.username,
                        'first_name': task.assigned_to.first_name,
                        'last_name': task.assigned_to.last_name,
                    },
                    'due_date': task.due_date.isoformat() if task.due_date else None,
                    'status': task.status,
                    'completion_report': task.completion_report,
                    'worked_hours': float(task.worked_hours) if task.worked_hours else None,
                    'created_at': task.created_at.isoformat(),
                    'updated_at': task.updated_at.isoformat(),
                })
            
            return Response({'tasks': tasks_data}, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class TaskUpdateAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    
    def put(self, request, task_id):
        try:
            user = request.user
            profile = user.profile
            
            task = get_object_or_404(Task, id=task_id)
            
            if not profile.is_superadmin() and not profile.is_admin():
                if task.assigned_to != user:
                    return Response(
                        {'error': 'You can only update your own tasks'}, 
                        status=status.HTTP_403_FORBIDDEN
                    )
            elif profile.is_admin():
                managed_user_ids = Profile.objects.filter(managed_by=user).values_list('user_id', flat=True)
                if task.assigned_to != user and task.assigned_to.id not in managed_user_ids:
                    return Response(
                        {'error': 'You can only update tasks assigned to you or users you manage'}, 
                        status=status.HTTP_403_FORBIDDEN
                    )
            
            data = json.loads(request.body)
            
            if data.get('status') == 'Completed':
                if not data.get('completion_report'):
                    return Response(
                        {'error': 'Completion report is required when status is Completed'}, 
                        status=status.HTTP_400_BAD_REQUEST
                    )
                if data.get('worked_hours') is None:
                    return Response(
                        {'error': 'Worked hours are required when status is Completed'}, 
                        status=status.HTTP_400_BAD_REQUEST
                    )
            
            if 'title' in data:
                task.title = data['title']
            if 'description' in data:
                task.description = data['description']
            if 'due_date' in data:
                task.due_date = datetime.strptime(data['due_date'], '%Y-%m-%d').date() if data['due_date'] else None
            if 'status' in data:
                task.status = data['status']
            if 'completion_report' in data:
                task.completion_report = data['completion_report']
            if 'worked_hours' in data:
                task.worked_hours = data['worked_hours']
            
            task.save()
            
            task_data = {
                'id': task.id,
                'title': task.title,
                'description': task.description,
                'assigned_to': {
                    'id': task.assigned_to.id,
                    'username': task.assigned_to.username,
                    'first_name': task.assigned_to.first_name,
                    'last_name': task.assigned_to.last_name,
                },
                'due_date': task.due_date.isoformat() if task.due_date else None,
                'status': task.status,
                'completion_report': task.completion_report,
                'worked_hours': float(task.worked_hours) if task.worked_hours else None,
                'created_at': task.created_at.isoformat(),
                'updated_at': task.updated_at.isoformat(),
            }
            
            return Response({'task': task_data}, status=status.HTTP_200_OK)
            
        except json.JSONDecodeError:
            return Response(
                {'error': 'Invalid JSON'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class TaskReportAPIView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    
    def get(self, request, task_id):
        try:
            user = request.user
            profile = user.profile
            
            if not profile.is_admin() and not profile.is_superadmin():
                return Response(
                    {'error': 'Only admins and super admins can access task reports'}, 
                    status=status.HTTP_403_FORBIDDEN
                )
            
            task = get_object_or_404(Task, id=task_id)
            
            if task.status != 'Completed':
                return Response(
                    {'error': 'Task is not completed yet'}, 
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            if profile.is_admin():
                managed_user_ids = Profile.objects.filter(managed_by=user).values_list('user_id', flat=True)
                if task.assigned_to != user and task.assigned_to.id not in managed_user_ids:
                    return Response(
                        {'error': 'You can only access reports for tasks assigned to you or users you manage'}, 
                        status=status.HTTP_403_FORBIDDEN
                    )
            
            report_data = {
                'id': task.id,
                'title': task.title,
                'assigned_to': {
                    'id': task.assigned_to.id,
                    'username': task.assigned_to.username,
                    'first_name': task.assigned_to.first_name,
                    'last_name': task.assigned_to.last_name,
                },
                'status': task.status,
                'completion_report': task.completion_report,
                'worked_hours': float(task.worked_hours) if task.worked_hours else None,
                'completed_at': task.updated_at.isoformat(),
            }
            
            return Response({'report': report_data}, status=status.HTTP_200_OK)
            
        except Exception as e:
            return Response(
                {'error': str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


def login_view(request):
    if request.user.is_authenticated:
        profile = request.user.profile
        if profile.is_superadmin():
            return redirect('/superadmin/dashboard/')
        elif profile.is_admin():
            return redirect('/admin/dashboard/')
        else:
            return redirect('/user/dashboard/')
    
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            profile = user.profile
            
            if profile.is_superadmin():
                return redirect('/superadmin/dashboard/')
            elif profile.is_admin():
                return redirect('/admin/dashboard/')
            else:
                return redirect('/user/dashboard/')
        else:
            messages.error(request, 'Invalid username or password.')
    
    return render(request, 'tasks/login.html')


@login_required
def logout_view(request):
    logout(request)
    return redirect('/login/')


@login_required
def superadmin_dashboard(request):
    profile = request.user.profile
    if not profile.is_superadmin():
        messages.error(request, 'Access denied. Super admin required.')
        return redirect('/login/')
    
    users = Profile.objects.all().select_related('user')
    tasks = Task.objects.all().order_by('-created_at')[:10]
    
    context = {
        'users': users,
        'tasks': tasks,
        'total_users': users.count(),
        'total_tasks': Task.objects.count(),
        'completed_tasks': Task.objects.filter(status='Completed').count(),
    }
    
    return render(request, 'tasks/superadmin_dashboard.html', context)


@login_required
def superadmin_manage_users(request):
    profile = request.user.profile
    if not profile.is_superadmin():
        messages.error(request, 'Access denied. Super admin required.')
        return redirect('/login/')
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'create_user':
            username = request.POST.get('username')
            email = request.POST.get('email')
            first_name = request.POST.get('first_name')
            last_name = request.POST.get('last_name')
            password = request.POST.get('password')
            role = request.POST.get('role')
            managed_by_id = request.POST.get('managed_by')
            
            if not all([username, email, password, role]):
                messages.error(request, 'Username, email, password, and role are required.')
            else:
                if role == 'superadmin':
                    existing_superadmin = Profile.objects.filter(role='superadmin').exists()
                    if existing_superadmin:
                        messages.error(request, 'Only one Super Admin is allowed. A Super Admin already exists.')
                        return redirect('/superadmin/manage-users/')
                
                try:
                    user = User.objects.create_user(
                        username=username,
                        email=email,
                        first_name=first_name,
                        last_name=last_name,
                        password=password
                    )
                    
                    managed_by = None
                    if managed_by_id and managed_by_id != '':
                        managed_by = User.objects.get(id=managed_by_id)
                    
                    Profile.objects.create(
                        user=user,
                        role=role,
                        managed_by=managed_by
                    )
                    
                    messages.success(request, f'User "{username}" created successfully.')
                    return redirect('/superadmin/manage-users/')
                    
                except User.DoesNotExist:
                    messages.error(request, 'Selected manager not found.')
                except Exception as e:
                    messages.error(request, f'Error creating user: {str(e)}')
        
        elif action == 'delete_user':
            user_id = request.POST.get('user_id')
            try:
                user = User.objects.get(id=user_id)
                if user == request.user:
                    messages.error(request, 'You cannot delete your own account.')
                else:
                    user_profile = user.profile
                    if user_profile.role == 'superadmin':
                        messages.error(request, 'Super Admin cannot be deleted.')
                        return redirect('/superadmin/manage-users/')
                    
                    username = user.username
                    user.delete()
                    messages.success(request, f'User "{username}" deleted successfully.')
                    return redirect('/superadmin/manage-users/')
            except User.DoesNotExist:
                messages.error(request, 'User not found.')
    
    users = Profile.objects.all().select_related('user')
    admins = Profile.objects.filter(role__in=['admin', 'superadmin']).select_related('user')
    existing_superadmin = Profile.objects.filter(role='superadmin').exists()
    
    context = {
        'users': users,
        'admins': admins,
        'existing_superadmin': existing_superadmin,
    }
    
    return render(request, 'tasks/manage_users.html', context)


@login_required
def admin_dashboard(request):
    profile = request.user.profile
    if not profile.is_admin() and not profile.is_superadmin():
        messages.error(request, 'Access denied. Admin access required.')
        return redirect('/login/')
    
    if profile.is_superadmin():
        all_tasks = Task.objects.all().order_by('-created_at')
        tasks = all_tasks[:10]
        managed_users = Profile.objects.filter(role='user')
    else:
        managed_user_ids = Profile.objects.filter(managed_by=request.user).values_list('user_id', flat=True)
        all_tasks = Task.objects.filter(
            Q(assigned_to=request.user) | Q(assigned_to_id__in=managed_user_ids)
        ).order_by('-created_at')
        tasks = all_tasks[:10]
        managed_users = Profile.objects.filter(managed_by=request.user)
    
    context = {
        'tasks': tasks,
        'managed_users': managed_users,
        'total_tasks': all_tasks.count(),
        'completed_tasks': all_tasks.filter(status='Completed').count(),
    }
    
    return render(request, 'tasks/admin_dashboard.html', context)


@login_required
def admin_create_task(request):
    profile = request.user.profile
    if not profile.is_admin() and not profile.is_superadmin():
        messages.error(request, 'Access denied. Admin access required.')
        return redirect('/login/')
    
    if request.method == 'POST':
        title = request.POST.get('title')
        description = request.POST.get('description')
        assigned_to_id = request.POST.get('assigned_to')
        due_date = request.POST.get('due_date')
        
        if not all([title, assigned_to_id]):
            messages.error(request, 'Title and assigned user are required.')
        else:
            try:
                assigned_user = Profile.objects.get(user_id=assigned_to_id)
                
                if not profile.is_superadmin():
                    if assigned_user.managed_by != request.user and assigned_user.user != request.user:
                        messages.error(request, 'You can only assign tasks to users you manage or yourself.')
                        return redirect('/admin/create-task/')
                
                task = Task.objects.create(
                    title=title,
                    description=description or '',
                    assigned_to=assigned_user.user,
                    due_date=datetime.strptime(due_date, '%Y-%m-%d').date() if due_date else None,
                )
                
                messages.success(request, f'Task "{task.title}" created successfully.')
                return redirect('/admin/dashboard/')
                
            except Profile.DoesNotExist:
                messages.error(request, 'Selected user not found.')
            except ValueError:
                messages.error(request, 'Invalid date format.')
    
    if profile.is_superadmin():
        assignable_users = Profile.objects.filter(role__in=['admin', 'user'])
    else:
        assignable_users = Profile.objects.filter(
            Q(managed_by=request.user) | Q(user=request.user)
        )
    
    context = {
        'assignable_users': assignable_users,
    }
    
    return render(request, 'tasks/create_task.html', context)


@login_required
def admin_manage_tasks(request):
    profile = request.user.profile
    if not profile.is_admin() and not profile.is_superadmin():
        messages.error(request, 'Access denied. Admin access required.')
        return redirect('/login/')
    
    if profile.is_superadmin():
        tasks = Task.objects.all().order_by('-created_at')
    else:
        managed_user_ids = Profile.objects.filter(managed_by=request.user).values_list('user_id', flat=True)
        tasks = Task.objects.filter(
            Q(assigned_to=request.user) | Q(assigned_to_id__in=managed_user_ids)
        ).order_by('-created_at')
    
    context = {
        'tasks': tasks,
    }
    
    return render(request, 'tasks/manage_tasks.html', context)


@login_required
def task_detail(request, task_id):
    profile = request.user.profile
    if not profile.is_admin() and not profile.is_superadmin():
        messages.error(request, 'Access denied. Admin access required.')
        return redirect('/login/')
    
    task = get_object_or_404(Task, id=task_id)
    
    if not profile.is_superadmin():
        managed_user_ids = Profile.objects.filter(managed_by=request.user).values_list('user_id', flat=True)
        if task.assigned_to != request.user and task.assigned_to.id not in managed_user_ids:
            messages.error(request, 'You can only view tasks assigned to you or users you manage.')
            return redirect('/admin/dashboard/')
    
    context = {
        'task': task,
    }
    
    return render(request, 'tasks/task_detail.html', context)


@login_required
def task_report(request, task_id):
    profile = request.user.profile
    if not profile.is_admin() and not profile.is_superadmin():
        messages.error(request, 'Access denied. Admin access required.')
        return redirect('/login/')
    
    task = get_object_or_404(Task, id=task_id)
    
    if not profile.is_superadmin():
        managed_user_ids = Profile.objects.filter(managed_by=request.user).values_list('user_id', flat=True)
        if task.assigned_to != request.user and task.assigned_to.id not in managed_user_ids:
            messages.error(request, 'You can only view reports for tasks assigned to you or users you manage.')
            return redirect('/admin/dashboard/')
    
    if task.status != 'Completed':
        messages.error(request, 'Task is not completed yet. Only completed tasks have reports.')
        return redirect(f'/admin/task/{task_id}/')
    
    context = {
        'task': task,
    }
    
    return render(request, 'tasks/task_report.html', context)


@login_required
def user_dashboard(request):
    profile = request.user.profile
    if not profile.is_user():
        messages.error(request, 'Access denied. User access required.')
        return redirect('/login/')
    
    tasks = Task.objects.filter(assigned_to=request.user).order_by('-created_at')
    
    total_tasks = tasks.count()
    completed_tasks = tasks.filter(status='Completed').count()
    in_progress_tasks = tasks.filter(status='In Progress').count()
    pending_tasks = tasks.filter(status='Pending').count()
    
    context = {
        'tasks': tasks[:10],
        'total_tasks': total_tasks,
        'completed_tasks': completed_tasks,
        'in_progress_tasks': in_progress_tasks,
        'pending_tasks': pending_tasks,
    }
    
    return render(request, 'tasks/user_dashboard.html', context)


@login_required
def user_my_tasks(request):
    profile = request.user.profile
    if not profile.is_user():
        messages.error(request, 'Access denied. User access required.')
        return redirect('/login/')
    
    tasks = Task.objects.filter(assigned_to=request.user).order_by('-created_at')
    
    context = {
        'tasks': tasks,
    }
    
    return render(request, 'tasks/user_my_tasks.html', context)


@login_required
def user_task_detail(request, task_id):
    profile = request.user.profile
    if not profile.is_user():
        messages.error(request, 'Access denied. User access required.')
        return redirect('/login/')
    
    task = get_object_or_404(Task, id=task_id)
    
    if task.assigned_to != request.user:
        messages.error(request, 'You can only view your own tasks.')
        return redirect('/user/dashboard/')
    
    if request.method == 'POST':
        status = request.POST.get('status')
        completion_report = request.POST.get('completion_report', '')
        worked_hours = request.POST.get('worked_hours', '')
        
        if status == 'Completed':
            if not completion_report:
                messages.error(request, 'Completion report is required when marking task as completed.')
                return redirect(f'/user/task/{task_id}/')
            if not worked_hours:
                messages.error(request, 'Worked hours are required when marking task as completed.')
                return redirect(f'/user/task/{task_id}/')
            
            try:
                worked_hours = float(worked_hours)
                if worked_hours <= 0:
                    raise ValueError()
            except ValueError:
                messages.error(request, 'Please enter a valid number for worked hours.')
                return redirect(f'/user/task/{task_id}/')
        
        task.status = status
        if status == 'Completed':
            task.completion_report = completion_report
            task.worked_hours = worked_hours
        else:
            task.completion_report = None
            task.worked_hours = None
        
        task.save()
        messages.success(request, f'Task "{task.title}" updated successfully.')
        return redirect(f'/user/task/{task_id}/')
    
    context = {
        'task': task,
    }
    
    return render(request, 'tasks/user_task_detail.html', context)