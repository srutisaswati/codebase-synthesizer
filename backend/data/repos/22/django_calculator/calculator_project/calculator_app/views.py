from django.shortcuts import render

def calculator_view(request):
    result = None

    if request.method == 'POST':
        num1 = request.POST.get('num1')
        num2 = request.POST.get('num2')
        operation = request.POST.get('operation')

        try:
            num1 = float(num1)
            num2 = float(num2)

            if operation == 'add':
                result = num1 + num2
            elif operation == 'sub':
                result = num1 - num2
            elif operation == 'mul':
                result = num1 * num2
            elif operation == 'div':
                result = num1 / num2 if num2 != 0 else "Cannot divide by zero"
        except:
            result = "Invalid input"

    return render(request, 'calculator.html', {'result': result})
