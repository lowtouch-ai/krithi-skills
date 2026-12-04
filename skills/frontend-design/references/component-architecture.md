# Component architecture

How to structure the code for a screen or component, once the visual design (`design-method.md`)
and the behavioural conventions (`guidelines.md`, `layout.md`) are decided. Adapted from patterns in
`addyosmani/agent-skills` (frontend-ui-engineering, MIT).

**Stack-neutral.** This file does not assume React, or any other framework; the examples below
happen to be in JSX because that is a common case, but the principles (colocation, composition,
separating data from presentation, a deliberate choice of where state lives) apply the same way in
Vue, Svelte, plain components or server-rendered templates. **The project's own conventions come
first, then `FRONTEND.md` if it states any, and these are the defaults only when neither says
otherwise.** Do not restructure code that already follows a different, consistent pattern just to
match the examples here.

## Reference-led design, when there is no design system

When `FRONTEND.md` is absent and the project has no existing patterns for this kind of screen
(`SKILL.md` Step 0), do not invent from scratch alone. Collect evidence first:

1. Study two or three screens of the same kind from a trusted reference (a product the brief names,
   or one the user points to) or, if none is given, the project's own closest existing screen.
2. Record what they decided: hierarchy, density, navigation, controls, responsive behavior,
   interaction states.
3. Turn that into a short design contract before building: the screen's job, its primary action,
   the states it must handle, its responsive rules, and patterns to reject for this brief.
4. Rebuild the useful structure with the product's own components, tokens, content and visual
   language. Never copy another product's branding, proprietary text, imagery or exact layout; use
   references as evidence for structure, not as a template to trace.

If no reference is available either, say so, document the assumptions you made instead, and check
the result against the project's existing design system once it is built.

## File structure

Colocate everything that belongs to one component instead of splitting by file type:

```
src/components/
  TaskList/
    TaskList.tsx          # implementation
    TaskList.test.tsx     # tests
    use-task-list.ts      # custom hook, if the state logic is non-trivial
    types.ts              # component-specific types, if needed
```

## Composition over configuration

Prefer a component that composes from parts over one configured by a growing prop list:

```tsx
// Prefer: composable
<Card>
  <CardHeader><CardTitle>Tasks</CardTitle></CardHeader>
  <CardBody><TaskList tasks={tasks} /></CardBody>
</Card>

// Avoid: over-configured
<Card title="Tasks" headerVariant="large" bodyPadding="md" content={<TaskList tasks={tasks} />} />
```

Keep each component doing one thing. A list item that renders, toggles and deletes is doing three
jobs; split the toggle and delete behaviour into callbacks the parent owns.

## Separate data from presentation

Split a container that fetches and owns state from a presentational component that only renders
what it is given. The container handles loading, error and empty states; the presentational
component assumes it already has data:

```tsx
// Container: owns data and its states
export function TaskListContainer() {
  const { tasks, isLoading, error, refetch, toggleTask, deleteTask } = useTasks();
  if (isLoading) return <TaskListSkeleton />;
  if (error) return <ErrorState message="Failed to load tasks" retry={refetch} />;
  if (tasks.length === 0) return <EmptyState message="No tasks yet" />;
  return <TaskList tasks={tasks} onToggle={toggleTask} onDelete={deleteTask} />;
}

// Presentation: only renders
export function TaskList({ tasks, onToggle, onDelete }: TaskListProps) {
  return (
    <ul role="list" className="divide-y">
      {tasks.map(t => <TaskItem key={t.id} task={t} onToggle={onToggle} onDelete={onDelete} />)}
    </ul>
  );
}
```

This keeps the loading/error/empty states (`layout.md`) in one place per screen instead of
scattered through presentational components.

## Choosing where state lives

Pick the simplest option that covers the need, in this order:

| State | Where it lives |
|---|---|
| Component-specific UI state | Local state |
| Shared between 2-3 sibling components | Lifted to their common parent |
| Theme, auth, locale (read-heavy, write-rare) | Context |
| Filters, pagination, shareable UI state | URL state (search params) |
| Remote data with caching | A server-state library the project already uses |
| Complex state shared app-wide | A global store the project already uses |

Do not add a new state-management library to a project that does not have one without agreement.
**Avoid prop drilling deeper than about three levels.** If props are passed through components that
do not use them themselves, lift the state to context or restructure the tree instead.
