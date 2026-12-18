@id("school-review")
permit(principal, action == Action::"publish", resource)
when {
  principal.reviewer &&
  principal.district == resource.district &&
  context.reviewed &&
  context.exactScope &&
  context.modePermitted &&
  context.current
};
