# UI Component Library

**Purpose**: Reference guide for all UI components included in the design system

---

## Overview

This library includes production-ready components for:
- Navigation (sidebar, header)
- Buttons (primary, secondary, danger, success)
- Forms (inputs, selects, textareas)
- Cards (stats, content)
- Tables (responsive, sortable)
- Modals (animated)
- Badges (status indicators)
- Loading indicators
- Notifications/toasts

All components support **dark mode** and are **fully responsive**.

---

## Buttons

### Primary Button

```html
<button class="bg-primary-600 hover:bg-primary-700 dark:bg-primary-500 dark:hover:bg-primary-600 text-white font-medium px-4 py-2 rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-2">
  Primary Action
</button>
```

### Secondary Button

```html
<button class="bg-gray-200 hover:bg-gray-300 dark:bg-gray-700 dark:hover:bg-gray-600 text-gray-900 dark:text-gray-100 font-medium px-4 py-2 rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-gray-500 focus:ring-offset-2">
  Secondary Action
</button>
```

### Danger Button

```html
<button class="bg-red-600 hover:bg-red-700 dark:bg-red-500 dark:hover:bg-red-600 text-white font-medium px-4 py-2 rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2">
  Delete
</button>
```

### Success Button

```html
<button class="bg-green-600 hover:bg-green-700 dark:bg-green-500 dark:hover:bg-green-600 text-white font-medium px-4 py-2 rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-2">
  Save
</button>
```

### Button with Icon

```html
<button class="inline-flex items-center space-x-2 bg-primary-600 hover:bg-primary-700 text-white font-medium px-4 py-2 rounded-lg">
  <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/>
  </svg>
  <span>Add New</span>
</button>
```

### Disabled Button

```html
<button disabled class="bg-gray-300 dark:bg-gray-700 text-gray-500 dark:text-gray-400 font-medium px-4 py-2 rounded-lg cursor-not-allowed opacity-50">
  Disabled
</button>
```

---

## Form Elements

### Text Input

```html
<div class="mb-4">
  <label for="name" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
    Name
  </label>
  <input
    type="text"
    id="name"
    name="name"
    class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:border-primary-500 focus:ring-2 focus:ring-primary-500/20 focus:outline-none"
    placeholder="Enter name"
  />
</div>
```

### Select Dropdown

```html
<div class="mb-4">
  <label for="status" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
    Status
  </label>
  <select
    id="status"
    name="status"
    class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:border-primary-500 focus:ring-2 focus:ring-primary-500/20 focus:outline-none"
  >
    <option value="">Select status</option>
    <option value="active">Active</option>
    <option value="inactive">Inactive</option>
  </select>
</div>
```

### Textarea

```html
<div class="mb-4">
  <label for="description" class="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
    Description
  </label>
  <textarea
    id="description"
    name="description"
    rows="4"
    class="w-full px-3 py-2 border border-gray-300 dark:border-gray-600 rounded-lg bg-white dark:bg-gray-800 text-gray-900 dark:text-gray-100 focus:border-primary-500 focus:ring-2 focus:ring-primary-500/20 focus:outline-none"
    placeholder="Enter description"
  ></textarea>
</div>
```

### Checkbox

```html
<div class="flex items-center mb-4">
  <input
    type="checkbox"
    id="agree"
    name="agree"
    class="w-4 h-4 text-primary-600 border-gray-300 dark:border-gray-600 rounded focus:ring-primary-500 focus:ring-2 dark:bg-gray-800"
  />
  <label for="agree" class="ml-2 text-sm text-gray-700 dark:text-gray-300">
    I agree to the terms and conditions
  </label>
</div>
```

### Radio Buttons

```html
<div class="space-y-2">
  <div class="flex items-center">
    <input
      type="radio"
      id="option1"
      name="options"
      value="1"
      class="w-4 h-4 text-primary-600 border-gray-300 dark:border-gray-600 focus:ring-primary-500 focus:ring-2 dark:bg-gray-800"
    />
    <label for="option1" class="ml-2 text-sm text-gray-700 dark:text-gray-300">
      Option 1
    </label>
  </div>
  <div class="flex items-center">
    <input
      type="radio"
      id="option2"
      name="options"
      value="2"
      class="w-4 h-4 text-primary-600 border-gray-300 dark:border-gray-600 focus:ring-primary-500 focus:ring-2 dark:bg-gray-800"
    />
    <label for="option2" class="ml-2 text-sm text-gray-700 dark:text-gray-300">
      Option 2
    </label>
  </div>
</div>
```

---

## Cards

### Basic Card

```html
<div class="bg-white dark:bg-gray-800 rounded-lg shadow dark:shadow-gray-700/50 p-6">
  <h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100 mb-2">
    Card Title
  </h2>
  <p class="text-gray-600 dark:text-gray-400">
    Card content goes here. This is a basic card component.
  </p>
</div>
```

### Stats Card

```html
<div class="bg-white dark:bg-gray-800 rounded-lg shadow dark:shadow-gray-700/50 p-6">
  <div class="flex items-center justify-between mb-2">
    <h3 class="text-sm font-medium text-gray-600 dark:text-gray-400">
      Total Users
    </h3>
    <svg class="w-8 h-8 text-primary-600 dark:text-primary-500" fill="currentColor" viewBox="0 0 20 20">
      <path d="M9 6a3 3 0 11-6 0 3 3 0 016 0zM17 6a3 3 0 11-6 0 3 3 0 016 0zM12.93 17c.046-.327.07-.66.07-1a6.97 6.97 0 00-1.5-4.33A5 5 0 0119 16v1h-6.07zM6 11a5 5 0 015 5v1H1v-1a5 5 0 015-5z"/>
    </svg>
  </div>
  <p class="text-3xl font-bold text-gray-900 dark:text-gray-100">
    1,234
  </p>
  <p class="text-sm text-green-600 dark:text-green-400 mt-2">
    ↑ 12% from last month
  </p>
</div>
```

### Card with Actions

```html
<div class="bg-white dark:bg-gray-800 rounded-lg shadow dark:shadow-gray-700/50 p-6">
  <div class="flex items-start justify-between mb-4">
    <div>
      <h3 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
        Resource Name
      </h3>
      <p class="text-sm text-gray-600 dark:text-gray-400 mt-1">
        Created 2 hours ago
      </p>
    </div>
    <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-400">
      Active
    </span>
  </div>
  <p class="text-gray-600 dark:text-gray-400 mb-4">
    Resource description and details go here.
  </p>
  <div class="flex items-center space-x-3">
    <button class="text-primary-600 dark:text-primary-400 hover:text-primary-700 dark:hover:text-primary-300 text-sm font-medium">
      Edit
    </button>
    <button class="text-red-600 dark:text-red-400 hover:text-red-700 dark:hover:text-red-300 text-sm font-medium">
      Delete
    </button>
  </div>
</div>
```

---

## Tables

### Basic Table

```html
<div class="overflow-x-auto">
  <table class="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
    <thead class="bg-gray-50 dark:bg-gray-800">
      <tr>
        <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
          Name
        </th>
        <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
          Status
        </th>
        <th class="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
          Actions
        </th>
      </tr>
    </thead>
    <tbody class="bg-white dark:bg-gray-900 divide-y divide-gray-200 dark:divide-gray-800">
      <tr class="hover:bg-gray-50 dark:hover:bg-gray-800">
        <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-900 dark:text-gray-100">
          John Doe
        </td>
        <td class="px-6 py-4 whitespace-nowrap">
          <span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-400">
            Active
          </span>
        </td>
        <td class="px-6 py-4 whitespace-nowrap text-sm font-medium">
          <button class="text-primary-600 dark:text-primary-400 hover:text-primary-700 mr-3">
            Edit
          </button>
          <button class="text-red-600 dark:text-red-400 hover:text-red-700">
            Delete
          </button>
        </td>
      </tr>
    </tbody>
  </table>
</div>
```

---

## Badges

### Status Badges

```html
<!-- Success/Active -->
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-400">
  Active
</span>

<!-- Warning/Pending -->
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-yellow-100 dark:bg-yellow-900/30 text-yellow-800 dark:text-yellow-400">
  Pending
</span>

<!-- Danger/Error -->
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-red-100 dark:bg-red-900/30 text-red-800 dark:text-red-400">
  Error
</span>

<!-- Info -->
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 dark:bg-blue-900/30 text-blue-800 dark:text-blue-400">
  Info
</span>

<!-- Neutral/Inactive -->
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 dark:bg-gray-800 text-gray-800 dark:text-gray-400">
  Inactive
</span>
```

### Badge with Icon

```html
<span class="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-green-100 dark:bg-green-900/30 text-green-800 dark:text-green-400">
  <svg class="w-3 h-3 mr-1" fill="currentColor" viewBox="0 0 20 20">
    <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd"/>
  </svg>
  Active
</span>
```

---

## Modals

### Basic Modal

```html
<!-- Modal backdrop -->
<div id="modal" class="fixed inset-0 z-50 overflow-y-auto hidden" aria-labelledby="modal-title" role="dialog" aria-modal="true">
  <div class="flex items-end justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
    <!-- Background overlay -->
    <div class="fixed inset-0 bg-gray-500 dark:bg-gray-900 bg-opacity-75 dark:bg-opacity-75 transition-opacity" onclick="closeModal()"></div>

    <!-- Modal panel -->
    <div class="inline-block align-bottom bg-white dark:bg-gray-800 rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-lg sm:w-full">
      <!-- Modal header -->
      <div class="bg-white dark:bg-gray-800 px-4 pt-5 pb-4 sm:p-6 sm:pb-4">
        <div class="sm:flex sm:items-start">
          <div class="mt-3 text-center sm:mt-0 sm:ml-4 sm:text-left w-full">
            <h3 class="text-lg leading-6 font-medium text-gray-900 dark:text-gray-100" id="modal-title">
              Modal Title
            </h3>
            <div class="mt-2">
              <p class="text-sm text-gray-500 dark:text-gray-400">
                Modal content goes here.
              </p>
            </div>
          </div>
        </div>
      </div>

      <!-- Modal footer -->
      <div class="bg-gray-50 dark:bg-gray-700 px-4 py-3 sm:px-6 sm:flex sm:flex-row-reverse">
        <button type="button" class="w-full inline-flex justify-center rounded-lg border border-transparent shadow-sm px-4 py-2 bg-primary-600 text-base font-medium text-white hover:bg-primary-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-primary-500 sm:ml-3 sm:w-auto sm:text-sm">
          Confirm
        </button>
        <button type="button" onclick="closeModal()" class="mt-3 w-full inline-flex justify-center rounded-lg border border-gray-300 dark:border-gray-600 shadow-sm px-4 py-2 bg-white dark:bg-gray-800 text-base font-medium text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-gray-500 sm:mt-0 sm:ml-3 sm:w-auto sm:text-sm">
          Cancel
        </button>
      </div>
    </div>
  </div>
</div>

<script>
function openModal() {
  document.getElementById('modal').classList.remove('hidden');
}

function closeModal() {
  document.getElementById('modal').classList.add('hidden');
}
</script>
```

---

## Loading Indicators

### Spinner

```html
<div class="flex items-center justify-center">
  <div class="animate-spin rounded-full h-8 w-8 border-b-2 border-primary-600"></div>
</div>
```

### Spinner with Text

```html
<div class="flex flex-col items-center justify-center space-y-3">
  <div class="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
  <p class="text-sm text-gray-600 dark:text-gray-400">Loading...</p>
</div>
```

### Progress Bar

```html
<div class="w-full bg-gray-200 dark:bg-gray-700 rounded-full h-2">
  <div class="bg-primary-600 h-2 rounded-full" style="width: 45%"></div>
</div>
```

---

## Alerts/Notifications

### Success Alert

```html
<div class="bg-green-50 dark:bg-green-900/20 border-l-4 border-green-500 p-4 rounded">
  <div class="flex">
    <svg class="h-5 w-5 text-green-500" fill="currentColor" viewBox="0 0 20 20">
      <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd"/>
    </svg>
    <div class="ml-3">
      <p class="text-sm text-green-800 dark:text-green-400">
        Your changes have been saved successfully!
      </p>
    </div>
  </div>
</div>
```

### Error Alert

```html
<div class="bg-red-50 dark:bg-red-900/20 border-l-4 border-red-500 p-4 rounded">
  <div class="flex">
    <svg class="h-5 w-5 text-red-500" fill="currentColor" viewBox="0 0 20 20">
      <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd"/>
    </svg>
    <div class="ml-3">
      <p class="text-sm text-red-800 dark:text-red-400">
        There was an error processing your request.
      </p>
    </div>
  </div>
</div>
```

---

## Navigation

### Sidebar Navigation

```html
<nav class="flex-1 space-y-1 px-2 py-4">
  <!-- Active item -->
  <a href="#" class="bg-primary-50 dark:bg-primary-900/20 text-primary-600 dark:text-primary-400 group flex items-center px-3 py-2 text-sm font-medium rounded-lg">
    <svg class="mr-3 flex-shrink-0 h-6 w-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"/>
    </svg>
    Dashboard
  </a>

  <!-- Inactive item -->
  <a href="#" class="text-gray-600 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-800 hover:text-gray-900 dark:hover:text-gray-100 group flex items-center px-3 py-2 text-sm font-medium rounded-lg">
    <svg class="mr-3 flex-shrink-0 h-6 w-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197M13 7a4 4 0 11-8 0 4 4 0 018 0z"/>
    </svg>
    Users
  </a>
</nav>
```

---

## Summary

**Component Categories:**
- ✅ Buttons (6 variants)
- ✅ Forms (inputs, select, textarea, checkbox, radio)
- ✅ Cards (basic, stats, with actions)
- ✅ Tables (responsive, hover states)
- ✅ Badges (5 status types, with icons)
- ✅ Modals (with backdrop, animations)
- ✅ Loading (spinners, progress bars)
- ✅ Alerts (success, error)
- ✅ Navigation (sidebar)

**All components include:**
- Dark mode support (`dark:` classes)
- Hover states
- Focus states
- Responsive design
- Accessibility (ARIA labels where needed)

---

**Next Steps:**
- Copy HTML examples into your templates
- Customize colors in tailwind.config.js
- Test in both light and dark modes
- Read `INTEGRATION_GUIDE.md` for implementation

**Last Updated**: 2025-10-30
